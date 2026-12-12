#!/usr/bin/python3 -I
"""Experimental physical SIM calls with handset audio. No history or recording."""
import csv
import json
import os
from pathlib import Path
import re
import runpy
import select
import socket
import struct
import secrets
import sys
import time

cell = runpy.run_path(str(Path(__file__).with_name('cellular.py')))
voice = runpy.run_path(str(Path(__file__).with_name('voice.py')))
hw = cell['hw']
check, query = hw.check, hw.query
states = ('active','held','dialing','ringing','incoming','waiting')


class CallPower:
    """Block lid suspend and idle sleep during calls. Keep desktop locking intact."""
    fd=None

    def update(self,phase):
        if phase in states or phase=='ending':
            if self.fd is None:
                import dbus
                manager=dbus.SystemBus().get_object('org.freedesktop.login1','/org/freedesktop/login1')
                handle=manager.Inhibit('handle-lid-switch:sleep','Cosmarchy Phone',
                    'Handset call','block',dbus_interface='org.freedesktop.login1.Manager')
                self.fd=handle.take()
        elif self.fd is not None:
            os.close(self.fd)
            self.fd=None


class PhoneAT(hw.m.AT):
    def cmd(self,c,*args,**kwargs):
        # A remote hangup can emit NO CARRIER just before a query response.
        # Consume the query's own terminator so it cannot answer the next AT.
        if c.startswith('ATD') or c=='ATA':
            self.FINAL=re.compile(r"^(OK|ERROR|[+]CM[ES] ERROR: .*|NO CARRIER|BUSY|NO ANSWER|NO DIALTONE)$")
        else:
            self.FINAL=re.compile(r"^(OK|ERROR|[+]CM[ES] ERROR: .*)$")
        return super().cmd(c,*args,**kwargs)


def destination(value):
    # No emergency, supplementary-service, USSD, pause or inline DTMF strings.
    return value == '*58259' or bool(re.fullmatch(r'(?:\+?1)?[2-9][0-9]{2}[2-9][0-9]{6}',value))


def identity(line):
    clip=line.startswith('+CLIP:')
    try:
        fields=next(csv.reader([line.split(':',1)[1]],skipinitialspace=True,strict=True))
    except (csv.Error,StopIteration):
        return ''
    if not clip:
        fields=fields[5:]
    # CLIP includes subaddress fields. CLCC may omit priority.
    if len(fields)<2 or len(fields)>(6 if clip else 5):
        return ''
    if len(fields)==6 or (not clip and len(fields)>=4):
        if fields[-1]=='1':
            return 'P'
        if fields[-1]!='0':
            return ''
    number,kind=fields[:2]
    if kind not in ('129','145','161') or not re.fullmatch(r'[+]?[0-9]{1,15}',number):
        return ''
    return ('+' if kind=='145' and not number.startswith('+') else '')+number


def calls(at):
    result = []
    for line in query(at, 'AT+CLCC', 3):
        if not line.startswith('+CLCC:'):
            continue
        m = re.match(r'^\+CLCC:\s*(\d+),\s*([01]),\s*([0-5]),\s*(\d+),',line)
        check(m and m[4]=='0', 'unsupported call')
        phase=states[int(m[3])]
        caller=''
        if m[2]=='1' and phase in ('incoming','waiting'):
            caller=identity(line)
            clips=[identity(x) for x in at.urc if x.startswith('+CLIP:')]
            if 'P' in clips:
                caller='P'
            elif clips and caller!='P':
                # Never substitute a number from an unrelated unsolicited event.
                if not caller or any(x!=caller for x in clips):
                    caller=''
        result.append((int(m[1]),phase,caller))
    return result


class Line:
    def __init__(self, at, report):
        self.at, self.report = at, report
        self.phase = 'ready'
        self.since = None
        self.changed = time.monotonic()
        self.last = None
        self.index = None
        self.token = 0
        self.pending = False
        self.update('ready')

    def update(self, phase, caller='', index=None):
        if (self.phase != phase or self.index != index or
                (self.last is not None and caller != self.last[2])):
            self.index=index
            self.changed = time.monotonic()
            self.token = secrets.randbelow(0xffffffff)+1
        self.phase = phase
        if phase == 'active' and self.since is None:
            self.since = time.monotonic()
        if phase in ('ready','ended','failed','busy'):
            self.since = None
            self.pending = False
        elapsed = int(time.monotonic()-self.since) if self.since is not None else 0
        if (phase,elapsed,caller,self.token) != self.last:
            self.report(phase,elapsed,self.token,caller)
            self.last = (phase,elapsed,caller,self.token)

    def refresh(self):
        current = calls(self.at)
        if len(current)>1:
            raise RuntimeError('multiple calls unsupported')
        if current:
            self.pending = True
            index,phase,caller=current[0]
            if phase=='incoming' and self.phase==phase and self.index==index and self.last[2]=='P':
                caller='P'
            self.update(phase,caller,index)
        elif self.phase in ('dialing','ending') and time.monotonic()-self.changed < 2:
            return
        elif self.pending:
            self.update('ended')

    def command(self, text):
        if text.startswith('cover:'):
            parts=text.split(':')
            if len(parts)!=3 or parts[1]!=str(self.token) or parts[2] not in ('answer','end'):
                return
            text=parts[2]
        if text in ('answer','end'):
            if not self.pending or (text=='answer' and self.phase!='incoming'):
                return
            # A call can be replaced while select() waits for a gesture.
            # Recheck even if the modem reuses the same call index.
            token=self.token
            self.refresh()
            if self.token!=token or self.index is None:
                return
            if text=='answer':
                query(self.at,'ATA',8)
                self.refresh()
                return
            target=(self.index,self.phase,self.last[2])
            self.update('ending')
            self.at.cmd('AT+CHUP',4,quiet=True)
            remaining=calls(self.at)
            # ATH is global. Never use it on a newly arrived call.
            if remaining==[target]:
                self.at.cmd('ATH',3,quiet=True)
                remaining=calls(self.at)
            check(remaining!=[target],'hangup unconfirmed')
            self.update('ended')
            if remaining:
                self.refresh()
        elif text.startswith('dial ') and self.phase in ('ready','ended','failed','busy'):
            number=text[5:]
            if not destination(number) or calls(self.at):
                return
            cell['home'](self.at)
            self.pending = True
            self.update('dialing')
            final,_=self.at.cmd('ATD'+number+';',8,quiet=True)
            if final != 'OK' and not calls(self.at):
                self.update('busy' if final=='BUSY' else 'failed')
            else:
                self.refresh()


def serve(at, directory, uid, report, handset):
    power=CallPower()
    def publish(phase,seconds,token,caller):
        # Never connect a ringing, unanswered or held call to the microphone.
        if phase in states:
            power.update(phase)
        handset.set_active(phase=='active')
        if phase not in states:
            power.update(phase)
        report(phase,seconds,token,caller,handset.active)

    flag = Path(hw.m.PARAMS,'allow_net')
    line = None
    ns = 'cosmo-phone-'+str(os.getpid())
    run = cell['run']
    run('ip','netns','add',ns)
    (directory/'namespace').write_text(ns)
    try:
        flag.write_text('1')
        hw.m.run('net')
        run('ip','link','set','ccmni0','netns',ns)
        check(not Path('/sys/class/net/ccmni0').exists(),'interface visible')
        # Keep the isolated data interface down. Request no Internet bearer.
        query(at,'AT+ECPI=4294967295')
        query(at,'AT+EIAAPN="connect",0')
        query(at,'AT+CGDCONT=1,"IP","connect"')
        hw.checkpoint()
        at.cmd('AT+CLIP=1',3,quiet=True)
        query(at,'AT+CFUN=1',30)
        end=time.monotonic()+45
        while cell['registered'](at)!=1:
            hw.checkpoint()
            check(time.monotonic()<end,'registration timeout')
            time.sleep(1)
        with socket.socket(socket.AF_UNIX,socket.SOCK_DGRAM) as sock:
            path = directory/'control'
            sock.bind(str(path))
            path.chmod(0o600)
            os.chown(path,uid,-1)
            line = Line(at,publish)
            last_check=0
            while True:
                hw.checkpoint()
                if time.monotonic()-last_check>10:
                    if not line.pending and not (line.phase=='ended' and time.monotonic()-line.changed<15):
                        cell['home'](at)
                    last_check=time.monotonic()
                handset.pump()
                line.refresh()
                at.urc.clear()
                if select.select([sock],[],[],.6 if line.pending else 1.5)[0]:
                    data=sock.recv(128)
                    if data.isascii():
                        line.command(data.decode())
    finally:
        try:
            if line and line.pending:
                line.command('end')
        finally:
            try:
                query(at,'AT+CFUN=4',30)
                check('+CFUN: 4' in query(at,'AT+CFUN?'), 'flight mode unconfirmed')
                print('Flight mode confirmed',flush=True)
            finally:
                power.update('off')
                flag.write_text('0')
                run('ip','netns','del',ns)


def main():
    uid=int(sys.argv[2])
    check(uid>=1000 and os.getuid()==0,'invalid phone user')
    directory=Path(f'/run/cosmarchy-phone-{uid}')
    cell['session'].__globals__.update(runtime=directory,owner=directory/'owner')
    if sys.argv[1]=='cleanup':
        try:
            cell['recover']()
        finally:
            voice['restore'](directory,uid)
        saved=directory/'namespace'
        if saved.is_file() and re.fullmatch(r'cosmo-phone-[0-9]+',saved.read_text()):
            cell['run']('ip','netns','del',saved.read_text(),required=False)
        return
    check(sys.argv[1]=='run','unknown mode')
    def report(phase,seconds=0,token=0,caller='',audio=False):
        kind={'incoming':1,'active':2,'held':2,'dialing':3,'ringing':3}.get(phase,0)
        if kind!=1:
            caller=''
        tmp=directory/'cover.tmp'
        tmp.touch(mode=0o600)
        tmp.write_bytes(struct.pack('>BIH',kind,token,min(seconds,65535))+caller.encode('ascii'))
        tmp.replace(directory/'cover')
        tmp=directory/'status.tmp'
        tmp.touch(mode=0o600)
        tmp.write_text(json.dumps(dict(phase=phase,seconds=seconds,caller=caller,audio=audio)))
        tmp.chmod(0o600)
        os.chown(tmp,uid,-1)
        tmp.replace(directory/'status')
        if seconds==0:
            print('Call state:',phase,flush=True)
    def ready(at):
        with voice['Voice'](directory,uid) as handset:
            serve(at,directory,uid,report,handset)

    def start(before):
        hw.m.AT=PhoneAT
        hw.m.cfg['VOICE']='yes'
        try:
            cell['session'](before,False,ready)
        finally:
            flag=Path(hw.m.PARAMS,'allow_aud')
            if flag.exists():
                flag.write_text('0')

    report('starting')
    try:
        hw.guarded(start)
    except InterruptedError:
        pass
    except Exception as exc:
        # Modem exception text may contain a dial string.
        import traceback
        frames=traceback.extract_tb(exc.__traceback__)
        sites=[f'{Path(f.filename).name}:{f.lineno}' for f in frames[-5:]]
        print('Phone stopped:',type(exc).__name__,*sites,flush=True)
        sys.exit(1)


if __name__=='__main__':
    main()
