"""PTY rehearsal using the deployed serial adapter and an independent receiver."""
import os
import sys
import time
import tty
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_transport import Receiver, sample, ACK, NAK, END, REQUEST, CANCEL, TransferError
from iap import Wire, internal

BANNER = (b'STM32L4xx In-Application Programming Application  (Version 1.0.0)\r\n'
          b'Main Menu\r\nDownload image to the internal Flash ----------------- 1\r\n'
          b'Download image to the external Flash ----------------- 2\r\n')


def rehearse(name, data, cancel=False, batch=False, paced=False):
    master,slave=os.openpty()
    tty.setraw(slave)
    os.set_blocking(slave,False)
    peer=Receiver([1,256])
    wire=Wire(slave,paced=paced)
    def get(n):
        import select
        result=b''
        while len(result)<n:
            if not select.select([master],[],[],5)[0]:
                raise TimeoutError('simulated loader timed out')
            result+=os.read(master,min(43,n-len(result)))
        return result
    def receiver():
        assert get(1)==b'1'
        os.write(master,b'Receive using YMODEM CRC\r\n'+peer.replies.popleft())
        peer.accept(get(133))
        os.write(master,peer.replies.popleft())
        time.sleep(0.05)
        os.write(master,peer.replies.popleft())
        initial=get(1029)
        if cancel:
            os.write(master,CANCEL)
            return
        os.write(master,REQUEST)
        while len(peer.output)<len(data):
            block=get(1029)
            if peer.expected==1:
                assert block==initial
            peer.accept(block)
            os.write(master,peer.replies.popleft())
            if paced and len(peer.output)<len(data):
                os.write(master,REQUEST)
        assert get(1)==END
        os.write(master,NAK)
        peer.accept(get(1))
        os.write(master,peer.replies.popleft())
        if batch:
            os.write(master,REQUEST)
            end=get(133)
            assert end==b'\x01\x00\xff'+bytes(130)
            os.write(master,ACK)
        os.write(master,b'Programming completed\r\n')
    try:
        with ThreadPoolExecutor(1) as pool:
            future=pool.submit(receiver)
            result=internal(wire,BANNER,name,data,lambda *_:None)
            future.result()
            assert peer.done and bytes(peer.output)==data
            assert b'completed' in result
            return peer.expected-1
    finally:
        os.close(master)
        os.close(slave)


class SerialTest(unittest.TestCase):
    def test_wrong_menu(self):
        with patch('iap.Wire.send') as tx:
            with self.assertRaises(TransferError):
                internal(Wire(-1),BANNER.replace(b' 1\r',b' 2\r'),'a.bin',sample(512),print)
            tx.assert_not_called()

    def test_paced(self):
        self.assertEqual(rehearse('test.bin',sample(263301),paced=True),258)

    def test_batch(self):
        self.assertEqual(rehearse('test.bin',sample(4097),batch=True),5)

    def test_cancel(self):
        with self.assertRaises(TransferError):
            rehearse('test.bin',sample(4097),cancel=True)

    def test_partial(self):
        write=os.write
        with patch('os.write',side_effect=lambda fd,b:write(fd,b[:37]) if len(b)>100 else write(fd,b)):
            self.assertEqual(rehearse('test.bin',sample(4097)),5)


if __name__=='__main__':
    unittest.main()
