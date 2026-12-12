"""Run the real sleep hook against a temporary marker and a fake nmcli."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

HOOK = Path(__file__).resolve().parents[1] / 'usr/lib/systemd/system-sleep/cosmo-wifi-sleep'


class WifiSleep(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.marker = self.root / 'restore'
        self.hook = HOOK.read_text().replace('/run/cosmo-wifi-restore', str(self.marker))
        fake = self.root / 'nmcli'
        fake.write_text("""#!/bin/sh
echo "$*" >> calls
case "$5" in
  '') echo "$STATE"; exit "$READ_RESULT" ;;
  off) exit "$OFF_RESULT" ;;
  on) exit "$ON_RESULT" ;;
  *) exit 99 ;;
esac
""")
        fake.chmod(0o755)
        (self.root/'sleep').symlink_to('/bin/true' if Path('/bin/true').exists() else '/usr/bin/true')

    def phase(self, name, state='enabled', read=0, off=0, on=0):
        env = dict(PATH=str(self.root) + os.pathsep + '/usr/bin:/bin', STATE=state,
                   READ_RESULT=str(read), OFF_RESULT=str(off), ON_RESULT=str(on))
        return subprocess.run(['/bin/sh','-s',name], input=self.hook, text=True,
                              env=env, cwd=self.root).returncode

    def test_enabled_once(self):
        self.assertEqual(self.phase('pre'), 0)
        self.assertTrue(self.marker.exists())
        self.assertEqual(self.phase('post'), 0)
        self.assertFalse(self.marker.exists())
        self.assertEqual(self.phase('post'), 0)
        self.assertEqual((self.root/'calls').read_text().splitlines(),
                         ['-w 3 radio wifi','-w 5 radio wifi off','-w 5 radio wifi on'])

    def test_disabled_or_unknown(self):
        for state in ['disabled', 'unknown', '']:
            self.marker.touch()
            self.assertEqual(self.phase('pre',state), 0)
            self.assertEqual(self.phase('post'), 0)
        self.assertEqual((self.root/'calls').read_text().splitlines(), ['-w 3 radio wifi']*3)

    def test_errors(self):
        self.assertNotEqual(self.phase('pre',read=1), 0)
        self.assertFalse(self.marker.exists())
        self.assertNotEqual(self.phase('pre',off=1), 0)
        self.assertFalse(self.marker.exists())
        self.assertEqual(self.phase('pre'), 0)
        self.assertNotEqual(self.phase('post',on=1), 0)
        self.assertTrue(self.marker.exists())
        self.assertEqual(self.phase('post'), 0)
        self.assertFalse(self.marker.exists())
