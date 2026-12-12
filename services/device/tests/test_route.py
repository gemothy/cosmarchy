import runpy
import unittest
from pathlib import Path
from unittest.mock import Mock, call, mock_open, patch

Codi = runpy.run_path(str(Path(__file__).resolve().parents[1]/'usr/local/sbin/cosmo-cover'))['Codi']


class Port(unittest.TestCase):
    def setUp(self):
        self.c = Codi.__new__(Codi)
        self.c.send = Mock(return_value=True)
        self.state = Mock(return_value='0')
        self.rail = mock_open()
        for item in (patch.dict(Codi.sync_port.__globals__,rd=self.state,log=Mock(),open=self.rail),
                     patch('os.path.exists',return_value=False),patch('time.sleep')):
            item.start()
            self.addCleanup(item.stop)

    def test_switch(self):
        self.c.sync_port()
        self.c.sync_port()
        self.assertEqual(self.c.send.call_args_list,[call(144,b'\0\2'),call(144,b'\0\1')])
        self.rail.assert_not_called()
        self.state.return_value='1'
        self.c.sync_port()
        self.c.sync_port()
        self.c.send.assert_called_with(144,b'\0\0')
        self.rail().write.assert_called_once_with('1\n')
        self.state.return_value='0'
        self.c.sync_port()
        self.assertEqual(self.c.send.call_count,5)
        self.rail().write.assert_called_once()

    def test_race(self):
        self.state.side_effect=['1','0','0','1']
        self.c.sync_port()
        self.c.sync_port()
        self.assertEqual(self.c.port,'unknown')
        self.rail.assert_not_called()
        self.assertEqual(self.c.send.call_count,2)

    def test_missing_sleep_and_failure(self):
        self.state.return_value=''
        self.c.sync_port()
        self.state.return_value='1'
        with patch('os.path.exists',return_value=True):
            self.c.sync_port()
        self.c.send.assert_not_called()
        self.c.send.return_value=False
        self.c.sync_port()
        self.rail.assert_not_called()
        self.assertEqual(self.c.port,'unknown')

    def test_partial(self):
        self.c.fd = -1
        self.c.drained=Mock(return_value=True)
        result=bytearray()
        def write(fd,packet):
            result.extend(packet[:3])
            return len(packet[:3])
        with patch('os.write',write):
            self.assertTrue(Codi.send(self.c,144,b'\0\2'))
        self.assertEqual(result, b'X!X!\0\0\0\x12\0\0\0\x90\0\0\0\1\0\2')
