import runpy
import unittest
from pathlib import Path
from unittest.mock import call, Mock, patch

mod = runpy.run_path(str(Path(__file__).resolve().parents[3]/'firmware/md1/cellular.py'))
connect = mod['connect']


class Cellular(unittest.TestCase):
    def test_registration_messages(self):
        for line in ['+CEREG: 3,1,"ab12","cd34",7', '+CEREG: 1,"ab12"', '+CSQ: 11,0']:
            self.assertFalse(mod['lost'](line))
        for line in ['+CEREG: 3,5', '+CEREG: 2', '+CGEV: NW PDN DEACT 1', '+EIF: 100, ifdown, 1']:
            self.assertTrue(mod['lost'](line))

    def test_bearer_split_reply(self):
        b = mod['Bearer']()
        b.read(['+CGEV: ME PDN ACT 1'])
        b.read(['+EIF: 100, ifup, 1, 192.0.2.4, 0'])
        self.assertEqual((b.aid, b.ifid, b.addr), (1, 100, '192.0.2.4'))
        with self.assertRaises(RuntimeError):
            b.read(['+EIF: 100, ifup, 1, 127.0.0.1, 0'])

    def test_refuse_roaming(self):
        for status in (3, 5):
            at = Mock()
            with patch.dict(connect.__globals__, report=Mock(), query=Mock(), registered=lambda _: status):
                with self.assertRaisesRegex(RuntimeError, 'registration denied'):
                    mod['attach'](at)

    def test_no_desktop_route_in_probe_and_cleanup(self):
        for failure in (False, True):
            run = Mock(return_value=Mock(stdout=b''))
            bearer = Mock(addr='192.0.2.2')
            hw = Mock()
            hw.m.PARAMS='/fake'
            probe = Mock(side_effect=TimeoutError if failure else None)
            with patch.dict(connect.__globals__, report=Mock(), hw=hw, run=run,
                            query=Mock(return_value=['+CFUN: 4']), Bearer=lambda:bearer,
                            attach=Mock(), probe=probe), patch.object(Path,'write_text') as write, \
                    patch.object(Path,'exists', return_value=False):
                if failure:
                    with self.assertRaises(TimeoutError):
                        connect(Mock(),True)
                else:
                    connect(Mock(),True)
                bearer.release.assert_called_once()
                self.assertEqual(write.call_args_list, [call('1'),call('0')])
                self.assertEqual(run.call_args.args[:3], ('ip','netns','del'))
                for c in run.call_args_list:
                    if 'route' in c.args and 'add' in c.args:
                        self.assertIn('-n', c.args)
                        self.assertIn('1.1.1.1/32', c.args)

    def test_driver_cleanup_on_attach_failure(self):
        hw = Mock()
        hw.m.PARAMS='/fake'
        with patch.dict(connect.__globals__, hw=hw, report=Mock(), run=Mock(),
                        query=Mock(return_value=['+CFUN: 4']), attach=Mock(side_effect=TimeoutError)), \
                patch.object(Path,'write_text') as write:
            with self.assertRaises(TimeoutError):
                connect(Mock(),False)
            self.assertEqual(write.call_args_list,[call('1'),call('0')])
