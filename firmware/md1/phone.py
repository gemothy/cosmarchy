#!/usr/bin/python3 -I
"""Experimental physical SIM call signaling. No history, no audio routing."""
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
hw = cell['hw']
check, query = hw.check, hw.query
states = ('active','held','dialing','ringing','incoming','waiting')


def destination(value):
    # No emergency, supplementary-service, USSD, pause or inline DTMF strings.
    return value == '*58259' or bool(re.fullmatch(r'(?:\+?1)?[2-9][0-9]{2}[2-9][0-9]{6}',value))


def calls(at):
    result = []
    for line in query(at, 'AT+CLCC', 3):
        if not line.startswith('+CLCC:'):
            continue
        m = re.match(r'^\+CLCC:\s*(\d+),\s*([01]),\s*([0-5]),\s*(\d+),',line)
        check(m and m[4]=='0', 'unsupported call')
        result.append((int(m[1]),states[int(m[3])]))
    return result


class Line:
    def __init__(self, at, report):
        self.at, self.report = at, report
        self.phase = 'ready'
        self.since = None
        self.changed = time.monotonic()
        self.last = None
        self.token = 0
        self.pending = False
        self.update('ready')

    def update(self, phase):
        if self.phase != phase:
            self.changed = time.monotonic()
            self.token = secrets.randbelow(0xffffffff)+1
        self.phase = phase
        if phase == 'active' and self.since is None:
            self.since = time.monotonic()
        if phase in ('ready','ended','failed','busy'):
            self.since = None
            self.pending = False
        elapsed = int(time.monotonic()-self.since) if self.since is not None else 0
        if (phase,elapsed) != self.last:
            self.report(phase,elapsed,self.token)
            self.last = (phase,elapsed)

    def refresh(self):
        current = calls(self.at)
        if len(current)>1:
            raise RuntimeError('multiple calls unsupported')
        if current:
            self.pending = True
            self.update(current[0][1])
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
        if text == 'end' and self.pending:
            self.update('ending')
            self.at.cmd('AT+CHUP',4,quiet=True)
            if calls(self.at):
                self.at.cmd('ATH',3,quiet=True)
            check(not calls(self.at),'hangup unconfirmed')
            self.update('ended')
        elif text == 'answer' and self.phase == 'incoming':
            if [s for _,s in calls(self.at)] == ['incoming']:
                query(self.at,'ATA',8)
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


def serve(at, directory, uid, report):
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
            line = Line(at,report)
            last_check=0
            while True:
                hw.checkpoint()
                if time.monotonic()-last_check>10:
                    if not line.pending:
                        cell['home'](at)
                    last_check=time.monotonic()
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
                flag.write_text('0')
                run('ip','netns','del',ns)


def main():
    uid=int(sys.argv[2])
    check(uid>=1000 and os.getuid()==0,'invalid phone user')
    directory=Path(f'/run/cosmarchy-phone-{uid}')
    cell['session'].__globals__.update(runtime=directory,owner=directory/'owner')
    if sys.argv[1]=='cleanup':
        cell['recover']()
        saved=directory/'namespace'
        if saved.is_file() and re.fullmatch(r'cosmo-phone-[0-9]+',saved.read_text()):
            cell['run']('ip','netns','del',saved.read_text(),required=False)
        return
    check(sys.argv[1]=='run','unknown mode')
    def report(phase,seconds=0,token=0):
        kind={'incoming':1,'active':2,'held':2,'dialing':3,'ringing':3}.get(phase,0)
        tmp=directory/'cover.tmp'
        tmp.touch(mode=0o600)
        tmp.write_bytes(struct.pack('>BIH',kind,token,min(seconds,65535)))
        tmp.replace(directory/'cover')
        tmp=directory/'status.tmp'
        tmp.write_text(json.dumps(dict(phase=phase,seconds=seconds)))
        tmp.chmod(0o600)
        os.chown(tmp,uid,-1)
        tmp.replace(directory/'status')
        if seconds==0:
            print('Call state:',phase,flush=True)
    report('starting')
    try:
        hw.guarded(lambda before:cell['session'](before,False,lambda at:serve(at,directory,uid,report)))
    except InterruptedError:
        pass
    except Exception as exc:
        # Modem exception text may contain a dial string.
        print('Phone stopped:',type(exc).__name__,flush=True)
        sys.exit(1)


if __name__=='__main__':
    main()
