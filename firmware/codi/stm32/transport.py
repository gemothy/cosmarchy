"""Internal application transfer logic. No serial port, GPIO or menu selection.
The caller supplies a bounded read and a write-all function.
"""
from binascii import crc_hqx
from struct import unpack_from

BASE = 0x08080000
LIMIT = 0x180000
ACK, NAK, REQUEST, CANCEL, END = b'\x06', b'\x15', b'C', b'\x18', b'\x04'


class TransferError(Exception):
    pass


def packet(seq, payload):
    if len(payload) not in (128, 1024):
        raise ValueError('bad packet length')
    seq &= 255
    header = bytes([1 if len(payload) == 128 else 2, seq, 255-seq])
    return header + payload + crc_hqx(payload, 0).to_bytes(2, 'big')


def blocks(name, image):
    if not 256 <= len(image) <= LIMIT:
        raise ValueError('invalid application size')
    stack, entry = unpack_from('<II', image)
    if not (0x20000000 < stack <= 0x200a0000 and stack%8 == 0 and entry&1
            and BASE <= entry-1 < BASE+len(image)):
        raise ValueError('invalid application vectors')
    if not name.endswith('.bin') or not all(c.isascii() and (c.isalnum() or c in '_.-') for c in name):
        raise ValueError('invalid application filename')
    meta = name.encode() + b'\x00' + str(len(image)).encode()
    if len(meta) >= 128:
        raise ValueError('filename too long')
    yield packet(0,meta.ljust(128,b'\0'))
    for i in range(0,len(image),1024):
        yield packet(1+i//1024,image[i:i+1024].ljust(1024,b'\x1a'))


def transfer(name, image, read, write_all):
    # Reject corrupted responses. A timeout after data could mean a lost ACK,
    # so do not guess which block the MCU expects next.
    packets = blocks(name,image)
    first = next(packets)
    if read() != REQUEST:
        raise TransferError('missing receiver request')

    def acknowledged(data, number):
        for attempt in range(5):
            write_all(data)
            reply = read()
            if reply == ACK:
                return
            if reply == NAK:
                continue
            if reply == CANCEL:
                raise TransferError('receiver cancelled')
            raise TransferError(f'uncertain acknowledgement for block {number}')
        raise TransferError(f'rejected block {number}')

    acknowledged(first,0)
    if read() != REQUEST:
        raise TransferError('missing first data request')
    for number, data in enumerate(packets,1):
        acknowledged(data,number)
    # ACK of the last block alone cannot confirm acceptance of the image.
    acknowledged(END,'end')
