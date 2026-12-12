"""Batch lpac's partial serial writes into complete commands on the Cosmo WWAN port."""
import json
import os
import re
import select
import subprocess
import tempfile
import time
import tty


def command_family(cmd):
    """Accept one complete command in lpac's AT serial format."""
    family, _, args = cmd.partition('=')
    if family in ('AT+CCHO', 'AT+CCHC', 'AT+CGLA') and args == '?':
        return family
    if family == 'AT+CCHO' and re.fullmatch(r'"(?:[0-9a-fA-F]{2}){5,16}"', args):
        return family
    if family == 'AT+CCHC' and re.fullmatch(r'[1-9]|1[0-9]', args):
        return family
    if family == 'AT+CGLA':
        match = re.fullmatch(r'(?:[1-9]|1[0-9]),([0-9]{1,4}),"((?:[0-9a-fA-F]{2})+)"', args)
        if match and int(match[1]) == len(match[2]):
            return family
    raise RuntimeError('malformed lpac command')


def read_lpac(binary, at, command):
    if command not in (('chip', 'info'), ('profile', 'list')):
        raise ValueError('Only inventory commands are supported')
    return _exchange(binary,at,command)


def write_reply(fd, data, timeout=3):
    # Keep a stalled child from blocking modem cleanup indefinitely.
    end=time.monotonic()+timeout
    view=memoryview(data)
    while view:
        remaining=end-time.monotonic()
        if remaining<=0 or not select.select([], [fd], [], remaining)[1]:
            raise TimeoutError('lpac stopped reading')
        try:
            n=os.write(fd,view)
        except BlockingIOError:
            continue
        if not n:
            raise BrokenPipeError('lpac transport closed')
        view=view[n:]


def _exchange(binary, at, command, *, server=None, secret=None):
    """Run the trusted helper. Keep activation data off argv, disk and the journal."""
    master, slave = os.openpty()
    try:
        tty.setraw(slave)
        os.set_blocking(master,False)
        env = dict(PATH='/usr/bin:/bin', LPAC_APDU='at', LPAC_APDU_AT_DEVICE=os.ttyname(slave))
        if server is not None:
            env.update(COSMO_HOST=server[0],COSMO_IP=server[1],LPAC_HTTP='curl')
        with tempfile.TemporaryFile(dir='/run') as output, subprocess.Popen(
            [binary, *command], env=env, stdin=subprocess.PIPE, stdout=output, stderr=subprocess.DEVNULL
        ) as child:
            try:
                if secret:
                    child.stdin.write(secret)
                child.stdin.close()
                deadline = time.monotonic() + (300 if server else 50)
                buf = b''
                while child.poll() is None:
                    if time.monotonic() > deadline:
                        raise TimeoutError('eSIM query timed out')
                    if not select.select([master], [], [], 0.1)[0]:
                        continue
                    buf += os.read(master, 4096)
                    if len(buf)>8192:
                        raise RuntimeError('unexpected lpac request length')
                    while b'\n' in buf:
                        line, buf = buf.split(b'\n',1)
                        cmd = line.strip().decode('ascii')
                        if not cmd:
                            continue
                        family = command_family(cmd)
                        try:
                            final, responses = at.cmd(cmd, 10, quiet=True)
                        except Exception:
                            raise RuntimeError(f'{family} timed out') from None
                        # lpac v2.3.0 at_expect only handles literal OK and ERROR.
                        if final != 'OK':
                            if family != 'AT+CCHC':
                                print(f'{family} refused',flush=True)
                            write_reply(master,b'\r\nERROR\r\n')
                            continue
                        for reply in responses:
                            if family=='AT+CCHO' and re.fullmatch(r'[1-9]|1[0-9]',reply):
                                reply='+CCHO: '+reply
                            if family=='AT+CGLA' and re.fullmatch(r'[0-9]+, *"?[a-fA-F0-9]+"?',reply):
                                reply='+CGLA: '+reply
                            if reply.startswith(family[2:]+':'):
                                reply = re.sub(r'^\+(CCHO|CGLA):\s*',r'+\1: ',reply)
                                reply = re.sub(r',\s+',',',reply)
                                write_reply(master, reply.encode('ascii')+b'\r\n')
                        write_reply(master,b'OK\r\n')
                if child.returncode!=0:
                    output.seek(0)
                    msg=output.read()
                    for phase in (b'es10c_get_eid',b'connect',b'channel',b'init',b'profile_info'):
                        if phase in msg:
                            print('failed phase:',phase.decode(),flush=True)
                    raise RuntimeError('lpac '+command[0]+' failed')
                output.seek(0)
                # A download emits progress and metadata before the final result.
                last=None
                for row in output:
                    if row.strip():
                        last=json.loads(row)
                if not last or last.get('type')!='lpa' or last['payload'].get('message')!='success':
                    raise RuntimeError('missing lpac result')
                return last['payload']
            finally:
                if child.poll() is None:
                    child.kill()
                    child.wait()
    finally:
        os.close(master)
        os.close(slave)
