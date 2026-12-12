from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import Mock, patch

helper=Path(__file__).resolve().parents[1]/'usr/local/sbin/cosmarchy-privacy'
code=runpy.run_path(str(helper))


class Privacy(unittest.TestCase):
    def test_rfkill_all_devices(self):
        with tempfile.TemporaryDirectory() as path,patch.dict(code['blocked'].__globals__,RF=Path(path)):
            for i in range(2):
                device=Path(path)/f'rfkill{i}'
                device.mkdir()
                (device/'type').write_text('wlan')
                (device/'soft').write_text(str(i))
            self.assertFalse(code['blocked']('wlan'))
            (Path(path)/'rfkill0/soft').write_text('1')
            self.assertTrue(code['blocked']('wlan'))

    def test_no_false_success(self):
        for idle,gps,service in [(False,True,False),(True,False,False),(True,True,True)]:
            with patch.dict(code['enforce'].__globals__,modem_idle=lambda:idle,gps_idle=lambda:gps,
                            active=lambda unit:service,blocked=lambda kind:True,run=Mock()):
                self.assertFalse(code['enforce']())

    def test_services_obey_marker(self):
        units=helper.parents[3]/'etc/systemd/system'
        for unit in ('cosmarchy-phone@.service','cosmarchy-cellular.service','cosmo-wifi.service',
                     'gpsd.service','bluetooth.service','gpsd.socket','gpsdctl@.service'):
            rule=units/(unit+'.d')/'60-cosmarchy-privacy.conf'
            self.assertIn('ConditionPathExists=!/run/cosmarchy-private',rule.read_text())

    def test_restore_respects_previous_settings(self):
        import json
        with tempfile.TemporaryDirectory() as path:
            directory=Path(path)/'private'
            directory.mkdir()
            (directory/'before').write_text(json.dumps(dict(wifi=False,wifi_enabled=False,
                bluetooth=False,socket=True,acl='acl',blocked={'bluetooth':True,'wlan':True})))
            run=Mock()
            with patch.dict(code['disable'].__globals__,ROOT=directory,run=run,state=Mock()):
                code['disable']()
            self.assertFalse(directory.exists())
            self.assertFalse(any('unblock' in c.args or 'bluetooth.service' in c.args for c in run.call_args_list))
            run.assert_any_call('nmcli','-w','8','radio','wifi','off')

    def test_gnss_gate_before_device_access(self):
        probe=runpy.run_path(str(helper.parents[5]/'firmware/gnss/probe.py'))
        with patch.object(Path,'exists',return_value=True),patch('os.open') as device:
            with self.assertRaisesRegex(RuntimeError,'privacy mode'):
                probe['observe'](1)
            device.assert_not_called()

    def test_no_restore_from_sleep_while_locked(self):
        import subprocess
        hook=helper.parents[3]/'usr/lib/systemd/system-sleep/cosmo-wifi-sleep'
        with tempfile.TemporaryDirectory() as tmp:
            marker=Path(tmp)/'marker'
            marker.touch()
            script=hook.read_text().replace('/run/cosmarchy-private',tmp).replace('/run/cosmo-wifi-restore',str(marker))
            subprocess.run(['/bin/sh','-s','post'],input=script,text=True,check=True)
            self.assertFalse(marker.exists())
