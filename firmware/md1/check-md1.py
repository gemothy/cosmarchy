#!/usr/bin/env python3
"""Check the bootloader handoff on a running Cosmo. No raw values printed."""
import struct
from pathlib import Path


def check(root):
    board = (root / 'compatible').read_bytes().split(b'\0')
    if b'planet,cosmo-communicator' not in board:
        print('Unexpected board')
        return 1
    panel = any(b'planet,cosmo-nt36672' in p.read_bytes().split(b'\0')
                for p in root.rglob('compatible'))
    print('NT36672 panel declared in Linux tree:', panel)
    info = root / 'chosen/ccci,modem_info_v2'
    raw = info.read_bytes() if info.exists() else b''
    header = False
    if len(raw) >= 44:
        base, size, error, version, count = struct.unpack_from('<QIIII', raw)
        header = bool(base and not error and version == 2
                      and 0 < size <= 65536 and 0 < count <= 128)
    print('LK modem header:', 'plausible' if header else 'missing or invalid')
    mem = root / 'reserved-memory'
    width = [int.from_bytes((mem / prop).read_bytes(), 'big')
             for prop in ('#address-cells', '#size-cells')]
    if width != [2, 2]:
        print('Unexpected memory cell widths')
        return 1
    regions = []
    for node in mem.glob('mblock-*-ccci*'):
        reg = (node / 'reg').read_bytes()
        if len(reg) != 16:
            print('Unexpected CCCI memory descriptor')
            return 1
        start, length = struct.unpack('>QQ', reg)
        if not start or not length or start + length > 2**64:
            print('Invalid CCCI range')
            return 1
        regions.append((start, start + length, (node / 'no-map').exists()))
    regions.sort()
    print('CCCI reservations:', len(regions), 'no-map:', sum(r[2] for r in regions))
    if any(a[1] > b[0] for a, b in zip(regions, regions[1:])):
        print('Overlapping CCCI ranges')
        return 1
    if header:
        print('Header points inside a no-map CCCI region:',
              any(n and lo <= base and base + size <= hi for lo, hi, n in regions))
    print('Inventory only. This cannot certify firmware, panel hardware or safe module loading.')
    return 0 if panel and header and len(regions) == 3 and sum(r[2] for r in regions) == 2 else 1


if __name__ == '__main__':
    try:
        raise SystemExit(check(Path('/sys/firmware/devicetree/base')))
    except OSError as error:
        print('Cannot read live Linux device tree:', type(error).__name__)
        raise SystemExit(2)
