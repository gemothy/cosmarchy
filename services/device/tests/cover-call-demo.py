#!/usr/bin/python3 -I
"""Simulated call only. Never open a modem or send to the phone socket."""
import os
import secrets
import socket
import struct
import time
from pathlib import Path

root=Path(os.environ['RUNTIME_DIRECTORY'])
if root!=Path('/run/cosmarchy-phone-demo') or os.getuid()!=0:
    raise SystemExit('Use a temporary systemd unit with its private runtime directory')
if Path('/dev/wwan0at0').exists():
    raise SystemExit('Turn off the live modem before this demo')


def publish(kind,token=0,elapsed=0,caller=b''):
    tmp=root/'tmp'
    tmp.write_bytes(struct.pack('>BIH',kind,token,elapsed)+caller)
    tmp.replace(root/'cover')


with socket.socket(socket.AF_UNIX,socket.SOCK_DGRAM) as sock:
    sock.bind(str(root/'control'))
    sock.settimeout(.4)
    try:
        for kind,caller in [(1,b'+14165550142'),(2,b''),(1,b'P')]:
            token=secrets.randbelow(0xffffffff)+1
            start=time.monotonic()
            print('Simulated', 'incoming' if kind==1 else 'connected',flush=True)
            while time.monotonic()-start < (160 if kind==1 else 60):
                publish(kind,token,int(time.monotonic()-start),caller)
                try:
                    cmd=sock.recv(64)
                except socket.timeout:
                    continue
                if cmd==f'cover:{token}:answer'.encode() and kind==1:
                    print('Simulated answer received',flush=True)
                    break
                if cmd==f'cover:{token}:end'.encode():
                    print('Simulated decline received' if kind==1 else 'Simulated end received',flush=True)
                    if kind==1:
                        raise SystemExit(0)
                    publish(0)
                    time.sleep(3)
                    break
            else:
                raise SystemExit('Gesture timed out')
    finally:
        publish(0)
