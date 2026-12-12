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


class SerialEvents(unittest.TestCase):
    @patch('os.write')
    def test_notification_after_final(self, write):
        cls = mod['hw'].m.AT
        at = cls.__new__(cls)
        at.fd, at.urc = 42, []
        at.lines = Mock(return_value=['+CGEV: ME PDN ACT 1', 'OK',
                                      '+EIF: 100, ifup, 1, 192.0.2.2, 0', '+CEREG: 5'])
        result, lines = at.cmd('AT', quiet=True)
        self.assertEqual((result,lines), ('OK',['+CGEV: ME PDN ACT 1']))
        b = mod['Bearer']()
        b.read(at.urc)
        self.assertEqual((b.aid, b.ifid, b.addr), (1, 100, '192.0.2.2'))
        self.assertTrue(mod['lost'](at.urc[-1]))

    def test_drop_at_setup(self):
        at = Mock()
        at.urc = []
        def cmd(command, *args, **kw):
            if command.startswith('AT+EAPNACT='):
                at.urc.extend(['+CGEV: ME PDN ACT 1','+EIF: 100, ifup, 1, 192.0.2.2, 0'])
            if command.startswith('AT+EPDN='):
                at.urc.append('+CGEV: NW PDN DEACT 1')
            return 'OK', []
        at.cmd.side_effect = cmd
        with patch.dict(connect.__globals__, report=Mock(), home=Mock()):
            with self.assertRaisesRegex(RuntimeError,'lost during setup'):
                mod['Bearer']().activate(at)


class CrashRecovery(unittest.TestCase):
    def setUp(self):
        import os, tempfile, json
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.hw = Mock()
        self.hw.m.PARAMS = root
        self.hw.m.WWAN_AT = root/'port'
        self.hw.m.nv_sums.return_value = {'cal':'test'}
        self.hw.idle_or_unloaded.side_effect = [False,True]
        self.flag = root/'allow_net'
        self.flag.write_text('1')
        self.owner = root/'owner'
        self.lock = root/'lock'
        self.owner.write_text(json.dumps(dict(token='ours',sums={'cal':'test'})))
        self.run = Mock(return_value=Mock(returncode=3))
        env = patch.dict(connect.__globals__, owner=self.owner, lock_path=self.lock, hw=self.hw,
                         run=self.run, tags_link=root/'link', stats=root/'stats')
        for ctx in (env, patch.dict(os.environ, INVOCATION_ID='ours')):
            ctx.start()
            self.addCleanup(ctx.stop)

    def test_shutdown(self):
        mod['recover']()
        self.hw.m.modem_off.assert_called_once()
        self.assertEqual(self.flag.read_text(),'0')
        self.assertFalse(self.owner.exists())
        mod['recover']()
        self.hw.m.modem_off.assert_called_once()

    def test_foreign_session(self):
        with patch.dict('os.environ', INVOCATION_ID='foreign'):
            with self.assertRaisesRegex(RuntimeError,'different session'):
                mod['recover']()
        self.hw.m.modem_off.assert_not_called()

    def test_locked(self):
        import fcntl
        with self.lock.open('w') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            with self.assertRaises(BlockingIOError):
                mod['recover']()
        self.hw.m.modem_off.assert_not_called()

    def test_manager_active(self):
        self.run.return_value.returncode=0
        with self.assertRaisesRegex(RuntimeError,'another modem'):
            mod['recover']()
        self.hw.m.modem_off.assert_not_called()

    def test_unclean_stop(self):
        self.hw.idle_or_unloaded.side_effect = [False,False]
        with self.assertRaisesRegex(RuntimeError,'shutdown failed'):
            mod['recover']()
        self.assertTrue(self.owner.exists())

    def test_calibration_mismatch(self):
        self.hw.m.nv_sums.return_value = {}
        with self.assertRaisesRegex(RuntimeError,'calibration changed'):
            mod['recover']()
