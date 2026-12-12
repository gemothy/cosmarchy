#!/usr/bin/python3 -I
"""Classify GPS traffic in memory. No coordinates, timestamps or raw payload output."""
import argparse
from collections import Counter
import functools
import json
import operator
import os
from pathlib import Path
import re
import resource
import select
import time

DEVICE='/dev/cosmo-gnss'
PARAMS=Path('/sys/module/cosmo_gnss/parameters')
NMEA=re.compile(rb'\$((?:GP|GN|GL|GA|GB|BD|GQ)(GGA|GSA|GSV|RMC|VTG|GLL|ZDA),[ -~]{0,240})\*([0-9A-Fa-f]{2})\r?\n')


def position(fields):
    """Validate NMEA degrees/minutes without retaining positions."""
    if len(fields)<4 or fields[1] not in (b'N',b'S') or fields[3] not in (b'E',b'W'):
        return False
    for value,maximum in ((fields[0],90),(fields[2],180)):
        n=len(str(maximum))
        if not re.fullmatch(rb'[0-9]{'+str(n).encode()+rb'}[0-5][0-9](?:\.[0-9]+)?',value):
            return False
        degrees=int(value[:n])
        if degrees>maximum or (degrees==maximum and value[n:].strip(b'0.')):
            return False
    return True


class Traffic:
    def __init__(self):
        self.buffer=b''
        self.received=0
        self.nontext=0
        self.valid=Counter()
        self.bad=0
        self.fix=False
        self.mtk=0

    def feed(self,data):
        self.received+=len(data)
        self.nontext+=sum(c not in (9,10,13) and not 32<=c<=126 for c in data)
        # Count candidate MediaTek binary sync words, including split boundaries.
        self.mtk+=(self.buffer[-1:]+data).count(b'\x04\x24')
        lines=(self.buffer+data).split(b'\n')
        self.buffer=lines.pop()[-256:]
        for line in lines:
            start=line.rfind(b'$')
            if start<0:
                continue
            m=NMEA.fullmatch(line[start:]+b'\n')
            if not m:
                continue
            if functools.reduce(operator.xor,m[1],0)!=int(m[3],16):
                self.bad+=1
                continue
            self.valid[m[2].decode('ascii')]+=1
            fields=m[1].split(b',')
            if m[2]==b'GGA' and len(fields)>6 and position(fields[2:6]) and fields[6] in (b'1',b'2',b'4',b'5'):
                self.fix=True
            if m[2]==b'RMC' and len(fields)>6 and position(fields[3:7]) and fields[2]==b'A':
                self.fix=True

    def report(self):
        return dict(bytes=self.received,nontext=self.nontext,nmea=dict(self.valid),
                    checksum_errors=self.bad,fix_reported=self.fix,binary_sync=self.mtk)


def observe(seconds):
    if Path('/run/cosmarchy-private').exists():
        raise RuntimeError('privacy mode')
    stats=Traffic()
    gate=PARAMS/'allow_open'
    if gate.read_text().strip()!='N' or (PARAMS/'power_fault').read_text().strip()!='N':
        raise RuntimeError('receiver unavailable')
    fd=None
    try:
        try:
            gate.write_text('1')
            fd=os.open(DEVICE,os.O_RDONLY|os.O_NONBLOCK|os.O_CLOEXEC)
        finally:
            gate.write_text('0')
        deadline=time.monotonic()+seconds
        while time.monotonic()<deadline:
            # Probe the ring immediately and periodically, including when a
            # notification preceded callback registration or was lost.
            try:
                data=os.read(fd,512)
            except BlockingIOError:
                select.select([fd],[],[],min(.5,max(0,deadline-time.monotonic())))
                continue
            if not data:
                break
            stats.feed(data)
    finally:
        if fd is not None:
            os.close(fd)
    if (PARAMS/'power_fault').read_text().strip()!='N':
        raise RuntimeError('receiver shutdown unconfirmed')
    print(json.dumps(stats.report()),flush=True)


if __name__=='__main__':
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    parser=argparse.ArgumentParser()
    parser.add_argument('--seconds',type=int,choices=range(1,121),default=15,metavar='1..120')
    observe(parser.parse_args().seconds)
