import os
from pathlib import Path
import select
import subprocess
import sys
import tempfile
import unittest

client=Path(__file__).resolve().parents[3]/'config/omarchy/cosmo-phone'


@unittest.skipUnless(sys.platform=='linux','inotify requires Linux')
class PhoneWatch(unittest.TestCase):
    def test_closed_panel_and_restarts(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)/'line'
            code=client.read_text().split('action=sys.argv[1]')[0]
            proc=subprocess.Popen([sys.executable,'-I','-c',code+'watch(Path(sys.argv[1]))',str(folder)],
                                  stdout=subprocess.PIPE,bufsize=0)
            def changed():
                self.assertTrue(select.select([proc.stdout],[],[],2)[0])
                self.assertEqual(proc.stdout.readline(),b'changed\n')
            try:
                changed()
                for i in range(2):
                    folder.mkdir()
                    changed()
                    temp=folder/'status.tmp'
                    temp.write_text('sensitive fixture')
                    self.assertFalse(select.select([proc.stdout],[],[],.08)[0])
                    temp.replace(folder/'status')
                    changed()
                    (folder/'status').unlink()
                    changed()
                    folder.rmdir()
                    changed()
            finally:
                proc.terminate()
                proc.wait(timeout=3)
                proc.stdout.close()
