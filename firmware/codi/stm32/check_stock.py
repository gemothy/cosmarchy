"""Offline consistency check for the paired Planet V1.1.1.16 + R1.1.1.14 archive, no device I/O."""
from pathlib import Path
import argparse
import hashlib
import struct

FILES = {
    "Cosmo_firmware-stem_ospi2_1_1_1_16.bin":
        (1191137,"627d807c6c365f9be617bb411823a1d6b7dc8d0123c9e9bbd5bfb5f56c315606"),
    "Cosmo_resource-stem_resource_1_1_1_14.bin":
        (15639712,"6b3e63d0a54ad6bf64a0fefb37c892a731dcbc570c7d31e4c2c116865c758419"),
}

def check(folder, version, resource):
    if (version,resource) != ('V1.1.1.16','R1.1.1.14'):
        raise ValueError('unknown or mismatched controller version')
    for name,(size,digest) in FILES.items():
        p = folder/name
        if p.stat().st_size != size:
            raise ValueError('size mismatch for '+name)
        data = p.read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError('hash mismatch for '+name)
        if 'firmware' in name:
            stack, reset = struct.unpack_from('<II',data)
            if not (0x20000000 < stack <= 0x200a0000 and stack%8 == 0 and reset&1
                    and 0x08080000 <= reset-1 < 0x08080000+size
                    and b'CODI:V1.1.1.16' in data and b'R1.1.1.14' in data):
                raise ValueError('unexpected application header')
        print(name, 'OK')

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('version',help='version returned by cosmarchy-cover status')
    parser.add_argument('resource',help='resource returned by cosmarchy-cover status')
    args = parser.parse_args()
    try:
        check(args.folder,args.version,args.resource)
    except (ValueError,OSError) as error:
        parser.error(str(error))
    print('Archive matches the reference hashes. Restore remains untested.')
