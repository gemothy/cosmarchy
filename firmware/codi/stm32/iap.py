"""Bounded application-only CODI transfer over an already exclusive raw tty.
No GPIO access, serial device opening, or resource/bootloader write route.
"""
import os
import re
import select
import time
from transport import ACK, NAK, REQUEST, END, blocks, packet, TransferError


class Wire:
    def __init__(self, fd, paced=False):
        self.paced = paced
        self.fd = fd
        self.buf = bytearray()

    def send(self, data):
        end = time.monotonic()+3
        pending = memoryview(data)
        while pending:
            left = end-time.monotonic()
            if left <= 0 or not select.select([], [self.fd], [], left)[1]:
                raise TransferError('TX deadline')
            try:
                n = os.write(self.fd, pending)
            except BlockingIOError:
                continue
            if n <= 0:
                raise TransferError('short write')
            pending = pending[n:]

    def read(self, seconds):
        if not self.buf:
            if not select.select([self.fd], [], [], seconds)[0]:
                return b''
            try:
                data = os.read(self.fd, 4096)
            except BlockingIOError:
                return b''
            if not data:
                raise TransferError('tty closed')
            self.buf.extend(data)
        result = bytes(self.buf[:1])
        del self.buf[:1]
        return result

    def prompt(self):
        # Ignore the printable transfer instructions. A request is an isolated C.
        end = time.monotonic()+12
        response = bytearray()
        while time.monotonic()<end and len(response)<4096:
            b = self.read(0.12)
            if b:
                response.extend(b)
            elif response.endswith(REQUEST):
                return
        raise TransferError('no CRC request')

    def deliver(self, data, index):
        # The stock receiver can request a repeat with C after ACKing the
        # metadata. Never interpret a NAK or timeout as a completed block.
        if self.paced and isinstance(index,int) and index>1:
            # Gemian slow mode. Let the loader complete programming and
            # explicitly open the next receive window before transmitting.
            invitation = self.read(4)
            if invitation != REQUEST:
                raise TransferError(f'block {index}: missing request {invitation!r}')
        for attempt in range(12):
            self.send(data)
            answer = self.read(35 if index < 2 else 5)
            if answer == ACK:
                return
            if answer in (REQUEST, NAK):
                if attempt in (2,8):
                    print('repeating',index,repr(answer),flush=True)
                if answer == NAK and self.paced:
                    invitation = self.read(3)
                    if invitation != REQUEST:
                        raise TransferError(f'block {index}: no request after NAK {invitation!r}')
                continue
            raise TransferError(f'block {index}: unexpected {answer!r}')
        raise TransferError(f'block {index}: too many retries')

    def finish(self):
        for _ in range(12):
            self.send(END)
            ch = self.read(4)
            if ch == ACK:
                break
            if ch not in (REQUEST, NAK):
                raise TransferError(f'end reply {ch!r}')
        else:
            raise TransferError('no final acknowledgement')
        # Some versions request an empty batch terminator. Do not send a
        # second filename or select a menu item after completion.
        tail = bytearray()
        until = time.monotonic()+5
        terminated = False
        while time.monotonic()<until and len(tail)<4096:
            b = self.read(0.35)
            if b:
                tail.extend(b)
            elif tail == REQUEST and not terminated:
                self.deliver(packet(0, bytes(128)),0)
                terminated = True
                tail.clear()
            elif tail:
                break
        if re.search(rb'(?i)failed|aborted|error|verification fail',tail):
            raise TransferError('loader reported failure')
        return bytes(tail)


def internal(wire, banner, name, data, progress):
    if (b'STM32L4xx In-Application Programming Application' not in banner
        or b'Main Menu' not in banner
        or not re.search(rb'Download image to the internal Flash +-+ +1\s',banner)
        or not re.search(rb'Download image to the external Flash +-+ +2\s',banner)):
        raise TransferError('unrecognized application loader')
    parts = list(blocks(name,data))
    wire.send(b'1')
    wire.prompt()
    wire.deliver(parts[0],0)
    if wire.read(35) != REQUEST:
        raise TransferError('expected CRC request after header')
    for index, block in enumerate(parts[1:],1):
        wire.deliver(block,index)
        if index == 1 or index%100 == 0 or index == len(parts)-1:
            progress(index,len(parts)-1)
    return wire.finish()
