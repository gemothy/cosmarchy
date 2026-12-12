"""Independent mock receiver. No hardware or firmware downloads."""
from pathlib import Path
import struct
import sys
import unittest
from collections import deque
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'stm32'))
from transport import transfer, TransferError, ACK, NAK, CANCEL, END, REQUEST, BASE


def crc(data):
    n=0
    for b in data:
        n ^= b << 8
        for _ in range(8):
            n = ((n << 1) ^ (0x1021 if n & 0x8000 else 0)) & 0xffff
    return n


class Receiver:
    def __init__(self, reject=()):
        self.replies=deque([REQUEST])
        self.rejected=set(reject)
        self.expected=0
        self.output=bytearray()
        self.done=False

    def accept(self,p):
        if p==END:
            assert self.size <= len(self.output) < self.size+1024
            assert all(b==0x1a for b in self.output[self.size:])
            del self.output[self.size:]
            self.done=True
            self.replies.append(ACK)
            return
        assert not self.done and p[1]==self.expected%256 and p[1]^p[2]==255
        assert (len(p),p[0])==((1029,2) if self.expected else (133,1))
        assert crc(p[3:-2])==int.from_bytes(p[-2:],'big')
        if self.expected in self.rejected:
            self.rejected.remove(self.expected)
            self.replies.append(NAK)
            return
        if self.expected:
            self.output.extend(p[3:-2])
            self.replies.append(ACK)
        else:
            self.name,length=p[3:-2].rstrip(b'\0').split(b'\0')
            self.size=int(length)
            self.replies.extend([ACK,REQUEST])
        self.expected+=1


def sample(length):
    return struct.pack('<II',0x2005f800,BASE+129)+bytes(i%251 for i in range(length-8))


def exercise(name,data):
    model=Receiver([0,1,255,256,257])
    transfer(name,data,model.replies.popleft,model.accept)
    assert model.done and model.output==data and model.name==name.encode()
    return model.expected-1


class Protocol(unittest.TestCase):
    def test_wrap_and_retry(self):
        self.assertEqual(exercise('mock.bin',sample(257*1024+7)),258)

    def test_aligned(self):
        self.assertEqual(exercise('mock.bin',sample(1024)),1)

    def test_no_skipped_block(self):
        for sequence in ([NAK]*5,[CANCEL],[b''],[b'\x86']):
            calls=[]
            replies=deque([REQUEST,ACK,REQUEST]+sequence)
            with self.assertRaises(TransferError):
                transfer('mock.bin',sample(3000),replies.popleft,calls.append)
            self.assertEqual([msg[1] for msg in calls],[0]+[1]*len(sequence))

    def test_bad_input(self):
        for data in (bytes(300),sample(20),sample(256)[:4]+bytes(252)):
            with self.assertRaises(ValueError):
                transfer('mock.bin',data,None,None)

    def test_missing_final_ack(self):
        responses=deque([REQUEST,ACK,REQUEST,ACK,b''])
        with self.assertRaises(TransferError):
            transfer('mock.bin',sample(1024),responses.popleft,lambda p:None)


if __name__=='__main__':
    unittest.main()
