from pathlib import Path
import subprocess
import tempfile
import unittest

source = Path(__file__).resolve().parents[1]/'usr/lib/systemd/system-sleep/cosmo-gadget-sleep'


class GadgetSleep(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.role = self.root/'role'
        self.role.write_text('device')
        self.marker = self.root/'marker'
        self.control = self.root/'soft_connect'
        self.control.touch()
        (self.root/'function').write_text('g_ether')
        (self.root/'state').write_text('configured')
        self.script = self.root/'hook'
        self.script.write_text(source.read_text()
            .replace('/sys/class/udc/11201000.usb', str(self.root))
            .replace('/sys/class/usb_role/11201000.usb-role-switch/role', str(self.role))
            .replace('/run/cosmo-gadget-restore', str(self.marker))
            .replace('sleep 2', ':'))

    def hook(self, phase):
        subprocess.run(['sh', self.script, phase], check=True, capture_output=True)

    def test_active_link(self):
        self.hook('pre')
        self.assertEqual(self.control.read_text().strip(),'disconnect')
        self.hook('post')
        self.assertEqual(self.control.read_text().strip(),'connect')
        self.assertFalse(self.marker.exists())

    def test_ignore_host_other_gadget_and_disconnected(self):
        for name, value in [('role','host'),('function','mass_storage'),('state','not attached')]:
            path = self.root/name
            previous = path.read_text()
            path.write_text(value)
            self.marker.touch()
            self.hook('pre')
            self.hook('post')
            self.assertFalse(self.marker.exists())
            self.assertEqual(self.control.read_text(),'')
            path.write_text(previous)

    def test_role_changed_during_sleep(self):
        self.hook('pre')
        self.role.write_text('host')
        self.hook('post')
        self.assertFalse(self.marker.exists())
        self.assertEqual(self.control.read_text().strip(),'disconnect')

    def test_disconnect_failed(self):
        self.control.unlink()
        self.control.mkdir()
        with self.assertRaises(subprocess.CalledProcessError):
            self.hook('pre')
        self.assertFalse(self.marker.exists())
