from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch

port = runpy.run_path(str(Path(__file__).resolve().parents[1]/'usr/local/bin/cosmarchy-port'))
sample = port['sample']


class PortTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = self.root = Path(temp.name)
        self.role = root/'class/usb_role/11201000.usb-role-switch/role'
        self.hdmi = root/'bus/i2c/devices/3-0025/hdmi'
        self.drm = root/'class/drm/card2-HDMI-A-1'
        for path in (self.role.parent, self.hdmi.parent, self.drm):
            path.mkdir(parents=True)
        self.role.write_text('device')
        self.hdmi.write_text('0')
        (self.drm/'status').write_text('disconnected')
        self.target = 'usb'
        context = patch.dict(sample.__globals__, route=lambda:self.target)
        context.start()
        self.addCleanup(context.stop)

    def test_hid(self):
        self.assertEqual(sample(self.root)[0], 'idle')
        self.role.write_text('host')
        node = self.root/'bus/usb/devices/1-1:1.0'
        node.mkdir(parents=True)
        (node/'bInterfaceClass').write_text('03')
        self.assertEqual(sample(self.root)[0], 'pending')
        (node/'driver').mkdir()
        self.assertEqual(sample(self.root)[0], 'usb')
        self.target = 'unknown'
        self.assertEqual(sample(self.root)[0], 'pending')

    def test_hub_alone_is_not_a_disk(self):
        self.role.write_text('host')
        for address in ('1-0:1.0','1-1:1.0'):
            node = self.root/'bus/usb/devices'/address
            node.mkdir(parents=True)
            (node/'bInterfaceClass').write_text('09')
        state, report = sample(self.root)
        self.assertEqual(state, 'pending')
        self.assertIn('hubs=1 interfaces=1',report)
        self.assertIn('mass_storage=0 disks_bound=0',report)

    def test_storage_requires_usb_disk(self):
        self.role.write_text('host')
        interface = self.root/'bus/usb/devices/1-2.1:1.0'
        (interface/'driver').mkdir(parents=True)
        (interface/'bInterfaceClass').write_text('08')
        block = self.root/'class/block'
        block.mkdir()
        (block/'mmcblk0').mkdir()
        (block/'mmcblk0/size').write_text('100')
        self.assertEqual(sample(self.root)[0], 'pending')
        disk = interface/'host1/target1/block/sda'
        disk.mkdir(parents=True)
        (block/'sda').symlink_to(disk)
        (disk/'size').write_text('0')
        self.assertEqual(sample(self.root)[0], 'pending')
        (disk/'size').write_text('4096')
        self.assertEqual(sample(self.root)[0], 'storage')
        (disk/'partition').write_text('1')
        self.assertEqual(sample(self.root)[0], 'pending')

    def test_monitor(self):
        self.target = 'hdmi'
        self.hdmi.write_text('1')
        (self.drm/'status').write_text('connected')
        (self.drm/'enabled').write_text('enabled')
        self.assertEqual(sample(self.root)[0], 'pending')
        block = bytearray(128)
        block[:8] = bytes.fromhex('00ffffffffffff00')
        block[126] = 1
        block[127] = -sum(block) % 256
        (self.drm/'edid').write_bytes(block)
        self.assertEqual(sample(self.root)[0], 'pending')
        (self.drm/'edid').write_bytes(block + bytes(128))
        self.assertEqual(sample(self.root)[0], 'hdmi')
        (self.drm/'edid').write_bytes(block + bytes(127) + b'x')
        self.assertEqual(sample(self.root)[0], 'pending')

    def test_watch(self):
        for states, result in [('iuuuiii',0), ('iuuiiii',1), ('iuuuuuu',1), ('uuuiiii',2)]:
            events = iter([('idle' if s=='i' else 'usb','') for s in states])
            with patch.dict(sample.__globals__,sample=lambda:next(events)), patch('time.sleep'), \
                 patch('time.monotonic',side_effect=range(100)), patch('builtins.print'):
                # Each transition consumes an extra timestamp for the log.
                limit = len(states)+1+sum(a!=b for a,b in zip(states,states[1:]))
                self.assertEqual(port['watch']('usb',limit+1),result)
