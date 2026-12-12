import runpy
import unittest
from pathlib import Path
from unittest.mock import patch

bridge = runpy.run_path(str(Path(__file__).resolve().parents[3] /
                            'config/omarchy/cosmo-device-status'))
complete = 'Radio offline\nSix partition checksums unchanged. End stage: idle\n'


class QuickSettings(unittest.TestCase):
    def test_redaction(self):
        report = complete + 'SIM status: READY\nPrivate field: secret\n'
        self.assertEqual(bridge['result']('sim', report), 'Ready · offline')
        report += 'eUICC returned a valid-length EID\nStored eSIM profiles: 1\nEnabled: 0\nDisabled: 1\n'
        self.assertEqual(bridge['result']('esim', report), '1 profile · 0 enabled')
        self.assertEqual(bridge['result']('esim', report.replace('Disabled: 1', 'Disabled: 2')),
                         'Check incomplete')

    def test_profile_classes(self):
        report = complete + 'eUICC returned a valid-length EID\nTest profiles: 1\nEnabled: 0\n'
        for total, expected in [(1, '1 test profile · 0 enabled'), (2, '2 total · 1 test · 0 enabled'),
                                (0, 'Check incomplete')]:
            data = report + f'Stored eSIM profiles: {total}\nDisabled: {total}\n'
            self.assertEqual(bridge['result']('esim', data), expected)

    def test_incomplete(self):
        for prefix in ['', 'Radio offline\n', complete.replace('idle', 'busy')]:
            self.assertEqual(bridge['result']('sim', prefix + 'SIM status: READY\n'),
                             'Check incomplete')

    @patch('subprocess.run')
    def test_no_unknown_actions(self, run):
        for name in ['inventory', 'read_cover']:
            with self.assertRaises(ValueError):
                bridge[name]('activate')
        run.assert_not_called()

    @patch('subprocess.run')
    def test_recovery(self, run):
        run.return_value.returncode = 0
        run.return_value.stdout = 'policy=auto requested=recovery charging=True'
        self.assertEqual(bridge['read_cover']('status'),
                         dict(available=False, label='Controller recovery'))

    @patch('subprocess.run')
    def test_missing_reply_keeps_wake_available(self, run):
        run.return_value.returncode = 0
        for link, label in [('stale','No reply · try Wake'),('waking','Waking…')]:
            run.return_value.stdout = f'policy=auto requested=on charging=True link={link}'
            result = bridge['read_cover']('status')
            self.assertEqual(result['label'],label)
            self.assertTrue(result['available'])
            self.assertFalse(result['on'])

    @patch('subprocess.run')
    def test_companion_sync(self, run):
        run.return_value.returncode = 0
        for power, applied, expected in [('on','cat',False), ('on','cosmorca',True),
                                         ('off','cosmorca',False)]:
            run.return_value.stdout = (f'policy=auto requested={power} link=responsive '
                                       f'selectable=1 companion=cosmorca applied={applied}')
            state = bridge['read_cover']('cosmorca')
            self.assertEqual(state['companion'], 'cosmorca')
            self.assertEqual(state['synced'], expected)

    @patch('subprocess.run')
    def test_cover_only(self, run):
        run.return_value.returncode = 0
        run.return_value.stdout = 'policy=auto requested=on charging=True last_rx_seconds=1'
        self.assertEqual(bridge['read_cover']('status')['label'], 'Auto · on · charging')
        run.assert_called_once_with(['/usr/local/bin/cosmarchy-cover', 'status'],
                                    capture_output=True, text=True, timeout=14)




class CellularBridge(unittest.TestCase):
    @patch('subprocess.run')
    def test_missing_service(self, run):
        run.return_value.stdout = 'LoadState=not-found\nActiveState=inactive'
        run.return_value.returncode = 0
        self.assertFalse(bridge['cellular']('status')['available'])
        self.assertEqual(run.call_count, 1)
        self.assertNotIn('sudo', run.call_args.args[0][0])

    @patch('subprocess.run')
    def test_no_arbitrary_unit_actions(self, run):
        with self.assertRaises(ValueError):
            bridge['cellular']('enable')
        run.assert_not_called()

    @patch('subprocess.run')
    def test_stale_state_does_not_override_inactive(self, run):
        run.return_value.stdout = 'LoadState=loaded\nActiveState=inactive'
        run.return_value.returncode = 0
        with patch('builtins.open') as op:
            self.assertFalse(bridge['cellular']('status')['running'])
            op.assert_not_called()


if __name__ == '__main__':
    unittest.main()
