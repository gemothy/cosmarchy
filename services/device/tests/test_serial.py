"""Exercise the private eSIM helper boundary with a real PTY and a synthetic chip."""
import os
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

transport=runpy.run_path(str(Path(__file__).resolve().parents[3]/'firmware/md1/transport.py'))
child=r'''
import os,signal,sys,time
signal.alarm(5)
assert sys.stdin.buffer.read()==b'fake-ticket'
assert 'fake-ticket' not in repr((os.environ,sys.argv))
fd=os.open(os.environ['LPAC_APDU_AT_DEVICE'],os.O_RDWR|os.O_NOCTTY)
for request,expected in [(b'AT+CCHO="A000000001"',b'+CCHO: 1\r\nOK\r\n'),
                        (b'AT+CGLA=1,4,"00AA"',b'+CGLA: 4,"9000"\r\nOK\r\n'),
                        (b'AT+CCHC=1',b'OK\r\n')]:
    os.write(fd,request[:4])
    time.sleep(.01)
    os.write(fd,request[4:]+b'\r\n')
    reply=b''
    while len(reply)<len(expected):
        reply+=os.read(fd,1024)
    assert reply==expected
print('{"type":"progress"}')
print('{"type":"lpa","payload":{"message":"success","code":0}}')
'''


class Serial(unittest.TestCase):
    def test_fragmented_commands(self):
        at=Mock()
        at.cmd.side_effect=[('OK',['1']),('OK',['+CEREG: 0','4, "9000"']),('OK',[])]
        with tempfile.TemporaryDirectory() as directory:
            script=Path(directory)/'fake.py'
            script.write_text(child)
            output=tempfile.TemporaryFile()
            with patch('tempfile.TemporaryFile',return_value=output):
                result=transport['_exchange'](sys.executable,at,(str(script),),
                    server=('test.invalid','192.0.2.1'),secret=b'fake-ticket')
            self.assertEqual(result['code'],0)
            self.assertEqual(at.cmd.call_count,3)
            self.assertTrue(all(c.kwargs['quiet'] for c in at.cmd.call_args_list))

    def test_short_writes(self):
        with patch('select.select',return_value=([],[42],[])),patch('os.write',side_effect=[BlockingIOError(),2,1]) as write:
            transport['write_reply'](42,b'abc')
            self.assertEqual(bytes(write.call_args.args[1]),b'c')

    def test_stall(self):
        with patch('select.select',return_value=([],[],[])),self.assertRaises(TimeoutError):
            transport['write_reply'](42,b'abc')
