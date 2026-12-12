#!/usr/bin/python3 -I
"""Cosmo physical-SIM LTE. Explicit desktop session or isolated test only."""
import fcntl
import ipaddress
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace

hw = SimpleNamespace(**runpy.run_path(str(Path(__file__).with_name('offline.py'))))
check, query, checkpoint = hw.check, hw.query, hw.checkpoint
dev = 'ccmni0'
runtime = Path('/run/cosmarchy-cellular')
state = runtime / 'state'
owner = runtime / 'owner'
lock_path = Path('/run/cosmarchy-sim.lock')
tags_link = Path('/usr/lib/firmware/cosmo-md1-lk-tags.bin')
stats = Path('/sys/class/net') / dev / 'statistics'


def report(label, **extra):
    tmp = state.with_suffix('.new')
    tmp.write_text(json.dumps(dict(label=label, **extra)))
    tmp.chmod(0o644)
    tmp.replace(state)


def run(*args, required=True, timeout=10):
    p = subprocess.run(args, capture_output=True, timeout=timeout)
    if required:
        check(p.returncode == 0, 'failed ' + args[0])
    return p


def registered(at):
    for line in query(at, 'AT+CEREG?'):
        match = re.match(r'^\+CEREG:\s*\d+,\s*(\d+)(?:,|$)', line)
        if match:
            return int(match[1])
    raise RuntimeError('missing registration status')


def home(at):
    check(registered(at) == 1, 'home registration required')
    check(not hw.m.modem_trouble(), 'modem exception')
    checkpoint()


def attach(at):
    report('Searching for LTE…')
    at.cmd('AT+CEREG=3', quiet=True)
    at.cmd('AT+CGEREP=1', quiet=True)
    query(at, 'AT+EIAAPN="connect",0')
    query(at, 'AT+CGDCONT=1,"IP","connect"')
    checkpoint()
    query(at, 'AT+CFUN=1', 30)
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        checkpoint()
        status = registered(at)
        if status == 1:
            break
        check(status in (0, 2, 4), 'registration denied or roaming')
        time.sleep(2)
    else:
        raise RuntimeError('registration timeout')
    for cmd in ['AT+EIFCONFIG=3', 'AT+EIAREG=1', 'AT+EDALLOW=1']:
        query(at, cmd)
    check(any(re.fullmatch(r'\+CGATT:\s*1', s) for s in query(at, 'AT+CGATT?')),
          'no packet service')
    home(at)


class Bearer:
    aid = ifid = addr = None

    def read(self, lines):
        for line in lines:
            a = re.match(r'^\+(?:CGEV: ME PDN ACT |EAPNACT: *|EPDN: *(?=\d+, *"new"))(\d+)', line)
            if a:
                self.aid = int(a[1])
            f = re.match(r'^\+EIF: *(\d+), *ifup, *1, *([0-9.]+)', line)
            if f:
                self.ifid = int(f[1])
                addr = ipaddress.IPv4Address(f[2])
                check(not (addr.is_unspecified or addr.is_loopback or addr.is_multicast), 'invalid address')
                self.addr = str(addr)

    def activate(self, at):
        report('Connecting…')
        at.urc.clear()
        query(at, 'AT+EAPNACT=1,"connect","default",0', 60)
        self.read(at.urc)
        deadline = time.monotonic() + 12
        while self.addr is None or self.aid is None:
            checkpoint()
            check(time.monotonic() < deadline, 'incomplete bearer')
            self.read(at.lines(.5))
        query(at, f'AT+EIF={self.ifid},"ifst","up",1')
        at.cmd(f'AT+EPDN={self.aid},"ifst",20', quiet=True)
        home(at)
        check(not any(lost(line) for line in at.urc), 'bearer lost during setup')
        at.urc.clear()

    def release(self, at):
        if self.aid is not None:
            at.cmd(f'AT+EAPNACT=0,{self.aid}', 20, quiet=True)
        if self.ifid is not None:
            at.cmd(f'AT+EIF={self.ifid},"ifst","down",1', quiet=True)


def probe(ns):
    # One IP route, no general resolver or fallback to the desktop. Validate
    # the DNS transaction and a real signed TLS response independently.
    prefix = ['ip', 'netns', 'exec', ns]
    run(*prefix, 'python3', '-I', '-c', """
import os, socket
tx = os.urandom(2)
request = tx + bytes.fromhex('01000001000000000000') + b'\\x07example\\x03com\\x00\\x00\\x01\\x00\\x01'
with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
    sock.settimeout(5)
    sock.connect(('1.1.1.1',53))
    sock.send(request)
    msg=sock.recv(2048)
    if msg[:2]!=tx or not msg[2]&128 or msg[3]&15 or not int.from_bytes(msg[6:8],'big'):
        raise ValueError('DNS failure')
""")
    print('Isolated DNS query passed', flush=True)
    run(*prefix, 'curl', '-q', '--noproxy', '*', '--interface', dev, '--fail',
        '--head', '--max-time', '8', 'https://1.1.1.1/')
    print('Isolated HTTPS HEAD passed', flush=True)


def lost(line):
    if re.match(r'^\+CGEV:.*(?:DEACT|DETACH)|^\+EIF:.*ifdown', line):
        return True
    # A reply includes reporting mode before status. A notification omits it.
    if line.startswith('+CEREG:'):
        return hw.m.cereg_stat(line) != 1
    return False


def monitor(at):
    while True:
        home(at)
        signal = next((int(m[1]) for s in query(at, 'AT+CSQ')
                       if (m := re.match(r'^\+CSQ:\s*(\d+),', s))), 99)
        size = sum(int((stats / name).read_text()) for name in ('tx_bytes','rx_bytes'))
        report('LTE connected', online=True, used=size,
               signal=signal if 0 <= signal <= 31 else None)
        for _ in range(10):
            checkpoint()
            lines = at.urc + at.lines(.5)
            at.urc.clear()
            for line in lines:
                check(not lost(line), 'registration or bearer lost')


def connect(at, isolated):
    ns = 'cosmarchy-probe-' + str(os.getpid()) if isolated else None
    ip = ['ip', '-n', ns] if ns else ['ip']
    bearer = Bearer()
    flag = Path(hw.m.PARAMS, 'allow_net')
    if ns:
        run('ip', 'netns', 'add', ns)
    try:
        flag.write_text('1')
        hw.m.run('net')
        if ns:
            run('ip', 'link', 'set', dev, 'netns', ns)
            check(not stats.exists(), 'interface isolation failed')
        prefix = ['ip', 'netns', 'exec', ns] if ns else []
        run(*prefix, 'sysctl', '-qw', f'net.ipv6.conf.{dev}.disable_ipv6=1')
        attach(at)
        bearer.activate(at)
        run(*ip, 'link', 'set', dev, 'mtu', '1400', 'up')
        run(*ip, 'addr', 'add', bearer.addr + '/32', 'dev', dev)
        if ns:
            run(*ip, 'route', 'add', '1.1.1.1/32', 'dev', dev)
            check(not run(*ip, 'route', 'show', 'default').stdout, 'unexpected route')
            probe(ns)
        else:
            run('ip', 'route', 'add', 'default', 'dev', dev, 'metric', '1050')
            monitor(at)
    finally:
        try:
            report('Disconnecting…')
            run(*ip, 'link', 'set', dev, 'down', required=False)
            query(at, 'AT+CFUN=4', 30)
            check(any(re.match(r'^\+CFUN:\s*4\b', l) for l in query(at,'AT+CFUN?')),
                  'flight mode unconfirmed')
            print('Flight mode confirmed', flush=True)
            bearer.release(at)
        finally:
            flag.write_text('0')
            if ns:
                run('ip', 'netns', 'del', ns)


def session(before, isolated, on_ready=None):
    # The file server can write to this copy only. Discard attach settings on exit.
    with tempfile.TemporaryDirectory(prefix='md1-', dir=runtime) as tmp:
        original = hw.g['FSDATA']
        shutil.copytree(original + '/data', tmp + '/data', symlinks=True)
        hw.g['FSDATA'] = tmp
        try:
            # Write only after guarded() acquired the common lock and verified
            # idle hardware. The token is private to this systemd invocation.
            if not isolated:
                token = os.environ['INVOCATION_ID']
                check(re.fullmatch('[0-9a-f]{32}', token), 'invalid invocation')
                marker = owner.with_suffix('.new')
                marker.touch(mode=0o600)
                marker.write_text(json.dumps(dict(token=token, sums=before)))
                marker.replace(owner)
            hw.inspect_cards(False, before, on_ready or (lambda at: connect(at, isolated)))
            if not isolated:
                owner.unlink()
        finally:
            hw.g['FSDATA'] = original


def recover():
    """ExecStopPost after an interrupted desktop session. Never boot MD1."""
    if not owner.exists():
        return
    record = json.loads(owner.read_text())
    check(record['token'] == os.environ.get('INVOCATION_ID'), 'different session')
    with lock_path.open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for service in ('ModemManager', 'cosmo-lte'):
            check(run('systemctl', 'is-active', '--quiet', service, required=False).returncode
                  in (3, 4), 'another modem manager is active')
        if not hw.idle_or_unloaded() or run('systemctl', 'is-active', '--quiet',
                                            hw.m.FSUNIT, required=False).returncode == 0:
            hw.m.modem_off()
        check(hw.idle_or_unloaded(), 'modem shutdown failed')
        flag = Path(hw.m.PARAMS, 'allow_net')
        if flag.exists():
            flag.write_text('0')
        if tags_link.is_symlink() and tags_link.readlink() == Path('/run/cosmarchy-md1/lk-tags.bin'):
            tags_link.unlink()
        check(not stats.exists() and not Path(hw.m.WWAN_AT).exists(), 'modem port left behind')
        check(hw.m.nv_sums() == record['sums'], 'calibration changed')
        owner.unlink()
        print('Verified modem cleanup after interruption', flush=True)


if __name__ == '__main__':
    if sys.argv[1:] == ['cleanup']:
        recover()
        sys.exit(0)
    if sys.argv[1:] == ['probe']:
        runtime = Path('/run/cosmarchy-cellular-probe')
        state = runtime / 'state'

    check(sys.argv[1:] in (['probe'], ['desktop']), 'choose probe or desktop')
    report('Starting modem…')
    try:
        hw.guarded(lambda before: session(before, sys.argv[1] == 'probe'))
    except InterruptedError:
        if not hw.idle_or_unloaded():
            sys.exit(1)
    except Exception as exc:
        print('Connection failed:', type(exc).__name__, flush=True)
        sys.exit(1)
