from pathlib import Path
import runpy
import unittest

probe=runpy.run_path(str(Path(__file__).resolve().parents[3]/'firmware/gnss/probe.py'))


def packet(text):
    check=0
    for b in text:
        check^=b
    return b'$'+text+b'*%02X\r\n'%check


class Receiver(unittest.TestCase):
    def test_fragmented(self):
        for width in range(1,64):
            stream=probe['Traffic']()
            code=packet(b'GNRMC,000000,A,0100.000,N,00200.000,E,0,0,010100,,,A')
            for i in range(0,len(code),width):
                stream.feed(code[i:i+width])
            self.assertTrue(stream.fix)
            self.assertEqual(stream.valid,{'RMC':1})
            self.assertNotIn('0100.000',str(stream.report()))

    def test_noise(self):
        stream=probe['Traffic']()
        stream.feed(b'\x00'*1024+b'\x04')
        self.assertLessEqual(len(stream.buffer),256)
        stream.feed(b'$'+packet(b'GPGGA,000000,,,,,0,0')+packet(b'GPRMC,000000,V,,,,').replace(b',V,',b',A,'))
        self.assertFalse(stream.fix)
        self.assertEqual((stream.mtk,stream.bad),(1,1))
        self.assertEqual(stream.valid,{'GGA':1})

    def test_invalid_fixes(self):
        for coords in (b',,,',b'0060.0,N,00000.0,E',b'9000.01,N,18000,E',b'0000,X,18000,E'):
            stream=probe['Traffic']()
            stream.feed(packet(b'GPGGA,120000,'+coords+b',1,8'))
            self.assertFalse(stream.fix)
        stream.feed(packet(b'GPGGA,120000,9000.0,S,18000.0,W,1,8'))
        self.assertTrue(stream.fix)

    def test_rejected_power_request_relocks(self):
        import tempfile
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            gate=root/'allow_open'
            gate.write_text('N')
            (root/'power_fault').write_text('N')
            with patch.dict(probe['observe'].__globals__,PARAMS=root),patch('os.open',side_effect=OSError()):
                with self.assertRaises(OSError):
                    probe['observe'](1)
            self.assertEqual(gate.read_text(),'0')

    def test_queued_data_without_notification(self):
        import tempfile
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            gate=root/'allow_open'
            gate.write_text('N')
            (root/'power_fault').write_text('N')
            sample=packet(b'GPGGA,000000,,,,,0,0')
            with patch.dict(probe['observe'].__globals__,PARAMS=root), \
                    patch('os.open',return_value=42),patch('os.close') as close, \
                    patch('os.read',side_effect=[BlockingIOError(),sample,b'']), \
                    patch('select.select',return_value=([],[],[])) as wait,patch('builtins.print') as emit:
                probe['observe'](2)
            close.assert_called_once_with(42)
            wait.assert_called_once()
            self.assertIn('"GGA": 1',emit.call_args.args[0])
            self.assertEqual(gate.read_text(),'0')
