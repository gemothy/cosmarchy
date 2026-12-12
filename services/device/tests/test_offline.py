"""Exercise the cancellation paths without opening any phone devices."""
import runpy
import signal
import unittest
from pathlib import Path
from unittest.mock import Mock, patch, call, mock_open

script=Path(__file__).resolve().parents[3]/'firmware/md1/offline.py'
offline=runpy.run_path(str(script))
inspect=offline['inspect_cards']


class OfflineCleanup(unittest.TestCase):
    def setUp(self):
        self.m=Mock()
        self.m.modem_trouble.return_value=None
        self.m.nv_sums.return_value={'before':1}
        self.m.stage.return_value='idle'
        self.switch=Mock()
        self.boot=Mock()
        self.query=Mock(return_value=['+CFUN: 4'])
        self.euicc=Mock()
        env=patch.dict(inspect.__globals__, m=self.m, switch=self.switch, cold_start=self.boot,
                       check_at_only=Mock(), query=self.query, euicc=self.euicc, stopping=False, print=Mock())
        for item in (env,patch('subprocess.run',return_value=Mock(returncode=0)),
                     patch.object(Path,'exists',return_value=True),patch('time.sleep')):
            item.start()
            self.addCleanup(item.stop)

    def test_unknown_stage_requires_unloaded_module(self):
        self.m.stage.return_value=None
        self.assertFalse(offline['idle_or_unloaded']())
        with patch.object(Path,'exists',return_value=False):
            self.assertTrue(offline['idle_or_unloaded']())
            self.m.stage.return_value='running'
            self.assertFalse(offline['idle_or_unloaded']())

    def test_sim_ready_requires_success(self):
        self.m.AT.return_value.cmd.return_value=('ERROR',['+CPIN: READY'])
        with self.assertRaisesRegex(RuntimeError,'SIM-ready'):
            inspect(False,{'before':1})
        self.m.modem_off.assert_called_once()

    def test_no_data_callback_for_locked_sim(self):
        start=Mock()
        self.m.AT.return_value.cmd.return_value=('OK',['+CPIN: SIM PIN'])
        with self.assertRaisesRegex(RuntimeError,'locked'):
            inspect(False,{'before':1},start)
        start.assert_not_called()
        self.m.modem_off.assert_called_once()

    def test_data_exception_still_powers_off(self):
        start=Mock(side_effect=TimeoutError)
        self.m.AT.return_value.cmd.return_value=('OK',['+CPIN: READY'])
        with self.assertRaises(TimeoutError):
            inspect(False,{'before':1},start)
        start.assert_called_once_with(self.m.AT.return_value)
        self.m.AT.return_value.close.assert_called_once()
        self.m.modem_off.assert_called_once()
        self.m.nv_sums.assert_called_once()

    def test_cancel_after_switch(self):
        self.switch.side_effect=lambda _:offline['request_stop'](signal.SIGTERM,None)
        with self.assertRaises(InterruptedError):
            inspect(True,{'before':1})
        self.switch.assert_has_calls([call('card2'),call('off')])
        self.boot.assert_not_called()
        self.m.modem_off.assert_called_once()
        self.m.nv_sums.assert_called_once()

    def test_cancel_after_boot(self):
        self.boot.side_effect=lambda:offline['request_stop'](signal.SIGINT,None)
        with self.assertRaises(InterruptedError):
            inspect(False,{'before':1})
        self.query.assert_any_call(self.m.AT.return_value,'AT+CFUN=4',30)
        self.m.AT.return_value.close.assert_called_once()
        self.m.modem_off.assert_called_once()
        self.switch.assert_not_called()

    def test_profile_query_error(self):
        self.euicc.side_effect=TimeoutError()
        with self.assertRaises(TimeoutError):
            inspect(True,{'before':1})
        self.query.assert_called_with(self.m.AT.return_value,'AT+ESUO=4')
        self.m.modem_off.assert_called_once()
        self.switch.assert_called_with('off')

    def test_reject_bad_shutdown(self):
        self.m.stage.return_value='running'
        with self.assertRaisesRegex(RuntimeError,'shutdown'):
            inspect(True,{'before':1})
        self.m.nv_sums.assert_called_once()
        self.switch.assert_called_once_with('card2')

    def test_check_after_close_error(self):
        self.m.AT.return_value.close.side_effect=OSError()
        with self.assertRaises(OSError):
            inspect(True,{'before':1})
        self.m.modem_off.assert_called_once()
        self.switch.assert_called_with('off')
        self.m.nv_sums.assert_called_once()

    def test_calibration_mismatch(self):
        with self.assertRaisesRegex(RuntimeError,'calibration'):
            inspect(True,{'before':2})

class LpacTransport(unittest.TestCase):
    transport=runpy.run_path(str(script.with_name('transport.py')))

    def test_lpac_commands(self):
        family=self.transport['command_family']
        for cmd in ('AT+CCHO=?','AT+CCHC=?','AT+CGLA=?','AT+CCHO="A000000001"',
                    'AT+CCHC=1','AT+CCHC=19','AT+CGLA=1,8,"00A40000"'):
            self.assertEqual(family(cmd),cmd.split('=')[0])

    def test_reject_malformed_requests(self):
        for cmd in ('AT+CCHO','AT+CCHO=""','AT+CCHC=0','AT+CCHC=20','AT+CCHC=1;other',
                    'AT+CGLA=1,4,"ABCD00"','AT+CGLA=1,3,"ABC"','AT+CCHC=1\rOTHER'):
            with self.subTest(cmd=cmd), self.assertRaisesRegex(RuntimeError,'malformed'):
                self.transport['command_family'](cmd)

    def test_inventory_only(self):
        with patch('os.openpty') as pty, self.assertRaises(ValueError):
            self.transport['read_lpac']('unused',None,('profile','enable'))
        pty.assert_not_called()


class AtOnly(unittest.TestCase):
    def test_stage_sequence(self):
        boot=offline['m'].modem_boot
        for network in (False,True):
            run=Mock()
            files=mock_open()
            with patch.dict(boot.__globals__,run=run,open=files,sh=Mock(),adc_raw=lambda:'0,0,0'), \
                 patch('os.path.isdir',return_value=False), patch('time.sleep'):
                if network:
                    boot()
                else:
                    boot(network=False)
            self.assertEqual(run.call_args_list,[call(x) for x in
                ['1a','1b','1c','1d','fs','at']+(['net'] if network else [])])
            self.assertEqual(any(c.args[0].endswith('/allow_net') for c in files.call_args_list),network)

    def test_require_handshake_and_isolation(self):
        check=offline['check_at_only']
        for hs,net,early,ifaces,ok in [('seen','N','N',[],True),('no','N','N',[],False),
                                      ('seen','Y','N',[],False),('seen','N','Y',[],False),
                                      ('seen','N','N',['ccmni0'],False)]:
            with self.subTest(hs=hs,net=net,early=early,ifaces=ifaces), \
                 patch.object(Path,'read_text',side_effect=['HS2 '+hs,net,early]), \
                 patch.object(Path,'glob',return_value=ifaces):
                if ok:
                    check()
                else:
                    with self.assertRaises(RuntimeError):
                        check()
