#!/usr/bin/python3 -I
"""Run the stock GPS daemon against a private virtual serial port, with no real device bindings."""
import collections
import json
import os
from pathlib import Path
import resource
import selectors
import socket
import subprocess
import tempfile
import time
import tty
from contextlib import contextmanager

MARKERS = {
    b'hal_gps_init: hal_gps_init': 'init',
    b'hal_gps_start: hal_gps_start': 'start',
    b'nvram_init_val not Ready': 'nvram_missing',
    b'chip is unknown': 'unknown_chip',
    b'open dsp successfully': 'opened',
    b'mnld_gps_start() success': 'started',
    b'hal2mnl_gps_stop: hal2mnl_gps_stop': 'stop',
    b'hal2mnl_gps_cleanup: hal2mnl_gps_cleanup': 'cleanup',
}


def command(root, device, logger):
    return ['bwrap', '--unshare-all', '--new-session', '--die-with-parent',
            '--cap-drop', 'ALL', '--clearenv', '--setenv', 'PATH', '/system/bin',
            '--setenv', 'LD_LIBRARY_PATH', '/system/lib', '--ro-bind', str(root), '/',
            '--dev', '/dev', '--proc', '/proc', '--tmpfs', '/data',
            '--dir', '/data/misc/gps', '--dir', '/data/vendor/gps',
            '--dir', '/data/agps_supl', '--tmpfs', '/tmp', '--dir', '/dev/socket',
            '--dev-bind', str(device), '/dev/stpgps', '--bind', str(logger), '/dev/socket/logdw',
            '--', '/system/bin/sim']


@contextmanager
def serial_port():
    master,slave=os.openpty()
    try:
        tty.setraw(slave)
        os.set_blocking(master,False)
        yield master,Path(os.ttyname(slave))
    finally:
        os.close(slave)
        os.close(master)


def run(root, tmp):
    if os.geteuid()==0:
        raise PermissionError('Run as an ordinary user')
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_FSIZE,(1048576,1048576))
    with tempfile.TemporaryDirectory(dir=tmp) as stage, socket.socket(socket.AF_UNIX,socket.SOCK_DGRAM) as log:
        logger=Path(stage)/'logdw'
        log.bind(str(logger))
        events=set()
        reads=collections.Counter()
        start=time.monotonic()
        with serial_port() as (pipe,device), selectors.DefaultSelector() as selector:
            selector.register(pipe,selectors.EVENT_READ)
            selector.register(log,selectors.EVENT_READ)
            with subprocess.Popen(command(root,device,logger),stdin=subprocess.DEVNULL,
                                  stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL) as child:
                try:
                    while child.poll() is None:
                        if time.monotonic()-start>52:
                            raise TimeoutError('simulation expired')
                        for key,_ in selector.select(.2):
                            if key.fileobj==pipe:
                                try:
                                    data=os.read(pipe,8192)
                                except BlockingIOError:
                                    continue
                                if data:
                                    reads[len(data)]+=1
                            else:
                                msg=log.recv(8192)
                                events.update(tag for pattern,tag in MARKERS.items() if pattern in msg)
                finally:
                    if child.poll() is None:
                        child.kill()
        return dict(status=child.returncode,events=sorted(events),
                    bytes=sum(k*v for k,v in reads.items()),read_sizes=dict(reads))


if __name__=='__main__':
    result=run(Path('root').resolve(),Path.cwd())
    print(json.dumps(result))
    if result['status'] or not {'opened','started','start'}.issubset(result['events']) or not result['bytes']:
        raise SystemExit(1)
