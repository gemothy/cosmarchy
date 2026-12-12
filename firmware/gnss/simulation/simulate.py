#!/usr/bin/python3 -I
"""Use installed vendor GPS software only in a temporary local sandbox."""
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory

observe=runpy.run_path(str(Path(__file__).with_name('observe.py')))
library_name=re.compile(r'[a-zA-Z0-9+@_.-]+[.]so')


def read(part,command):
    return subprocess.check_output(['sudo','-n','debugfs','-c','-R',command,
                                    '/dev/disk/by-partlabel/'+part],
                                   stderr=subprocess.DEVNULL,timeout=10)


def copy_elf(part,source,dest):
    blob=read(part,'cat '+source)
    if not blob.startswith(b'\x7fELF\x01\x01') or blob[18:20]!=b'\x28\x00':
        raise ValueError('Expected 32-bit ARM ELF at '+source)
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_bytes(blob)
    dest.chmod(0o700)


def stage(root,client):
    libs={}
    for part,d in [('system','/system/lib'),('vendor','/lib'),
                   ('system','/system/lib/vndk-sp-28'),('system','/system/lib/vndk-28')]:
        for row in read(part,'ls -p '+d).decode().splitlines():
            fields=row.split('/')
            if len(fields)>5 and fields[2].startswith('10') and library_name.fullmatch(fields[5]):
                libs.setdefault(fields[5],(part,d+'/'+fields[5]))
    for folder in ('dev','proc','data','tmp'):
        (root/folder).mkdir(parents=True)
    copy_elf('system','/system/bin/linker',root/'system/bin/linker')
    daemon=root/'vendor/bin/mnld'
    copy_elf('vendor','/bin/mnld',daemon)
    hal=root/'system/lib/gps.default.so'
    copy_elf('vendor','/lib/hw/gps.default.so',hal)
    sim=root/'system/bin/sim'
    sim.write_bytes(client.read_bytes())
    sim.chmod(0o700)
    pending=[daemon,hal]
    seen=set()
    while pending:
        deps=subprocess.check_output(['readelf','-dW',pending.pop()],text=True,env={'PATH':'/usr/bin','LC_ALL':'C'})
        for name in re.findall(r'NEEDED.*?\[(.*?)\]',deps):
            if name in seen:
                continue
            if name not in libs:
                raise ValueError('Missing dependency')
            seen.add(name)
            dest=root/'system/lib'/name
            copy_elf(*libs[name],dest)
            pending.append(dest)


if __name__=='__main__':
    if os.geteuid()==0 or len(sys.argv)!=2:
        sys.exit('Run as the desktop user with the compiled simulator client path')
    tmp=Path('/run/user')/str(os.getuid())
    if subprocess.check_output(['findmnt','-no','FSTYPE','-T',tmp],text=True).strip()!='tmpfs':
        sys.exit('RAM-backed runtime directory required')
    with TemporaryDirectory(dir=tmp) as folder:
        root=Path(folder)/'root'
        stage(root,Path(sys.argv[1]))
        result=observe['run'](root,tmp)
        print(json.dumps(result))
        if result['status'] or not {'opened','started','start'}.issubset(result['events']) or not result['bytes']:
            sys.exit(1)
