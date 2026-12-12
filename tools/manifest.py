#!/usr/bin/env python3
"""Emit sha256sum -c input for the shipped reference device or desktop files."""
import argparse
import hashlib
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def entries(group):
    if group=='desktop':
        base=ROOT/'config/omarchy'
        for path in sorted(base.rglob('*')):
            if not path.is_file():
                continue
            rel=path.relative_to(base)
            if rel.parts[0]=='plugins' and path.suffix in ('.qml','.png','.json'):
                yield path,Path('.config/omarchy')/rel
            elif path.parent==base and path.name.startswith('cosmo-'):
                yield path,Path('.local/bin')/rel
    elif group=='system':
        base=ROOT/'services/device'
        for folder in ('etc','usr'):
            for path in sorted((base/folder).rglob('*')):
                if path.is_file():
                    yield path,Path('/')/path.relative_to(base)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('group',choices=('desktop','system'))
    for source,target in entries(parser.parse_args().group):
        print(hashlib.sha256(source.read_bytes()).hexdigest(),' '+str(target))
