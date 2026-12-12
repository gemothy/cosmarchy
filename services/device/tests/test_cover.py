import runpy, unittest, struct
from pathlib import Path
from unittest.mock import Mock, patch

code=runpy.run_path(str(Path(__file__).resolve().parents[1]/'usr/local/sbin/cosmo-cover'))
Policy=code['OpenCover']
Codi=code['Codi']

class CoverTests(unittest.TestCase):
    def test_charge_then_unplug(self):
        p=Policy(0,True)
        self.assertTrue(p.on(600))
        p.update(601,False)
        self.assertTrue(p.on(630))
        self.assertFalse(p.on(631))
        p.update(632,True)
        self.assertTrue(p.on(1200))

    def test_timeout(self):
        p=Policy(0,False)
        self.assertFalse(p.on(30))
        p.update(50,False,'wake')
        self.assertTrue(p.on(79))
        self.assertFalse(p.on(80))

    def test_override(self):
        p=Policy(0,True)
        p.update(2,True,'toggle')
        self.assertFalse(p.on(3))
        p.update(4,True,'toggle')
        self.assertTrue(p.on(5))
        p.update(6,False,'on')
        self.assertTrue(p.on(400))
        p.update(401,False,'auto')
        self.assertFalse(p.on(432))

    def test_cover_buttons(self):
        press = code['cover_press']
        command = code['button_command']
        p = Policy(0, True)
        for key in (148, 202):
            self.assertTrue(press((1, key, 1), key))
            for event in [(1, key, 0), (1, key, 2), (1, 1, 1), (5, 0, 1)]:
                self.assertFalse(press(event, key))
            p.update(key, True, command(p, key, 'status', False, False))
        self.assertTrue(p.on(205))
        self.assertEqual(command(p, 148, '', False, False), 'toggle')
        self.assertEqual(command(p, 148, 'off', False, False), 'off')
        self.assertEqual(command(p, 202, '', True, False), '')
        self.assertEqual(command(p, 202, '', False, True), '')
        self.assertEqual(command(p, False, 'status', False, False), 'status')

    def test_button_on_battery(self):
        p = Policy(0, False)
        self.assertFalse(p.on(40))
        p.update(40, False, code['button_command'](p, 202, '', False, False))
        self.assertTrue(p.on(69))
        self.assertFalse(p.on(70))

    def test_packets(self):
        m=Mock(timeout_ms=60000)
        Codi.keep_lit(m)
        self.assertEqual([(c.args[0],c.args[1]) for c in m.send.call_args_list],
                         [(16,b'\0\0'),(131,struct.pack('>I',60000)),(121,struct.pack('>III',1,0,1))])
        m.reset.assert_not_called()

    def test_version(self):
        c = Codi.__new__(Codi)
        for invalid in (b'',b'CODI:injected',b'CODI:unknown\n'):
            c.handle(2, b'\x00'*4+invalid)
            self.assertEqual(c.firmware,'unknown')
        label = b'CODI:V1.1.1.14'
        c.handle(2,struct.pack('>I',len(label))+label+b'\0')
        self.assertEqual(c.firmware,'V1.1.1.14')

    def test_controller_restart(self):
        for name in ('Cosmarchy-dev','Cosmarchy-safe'):
            c = Codi.__new__(Codi)
            c.port = 'usb'
            data = b'CODI:'+name.encode()
            c.handle(2,struct.pack('>I',len(data))+data+b'\0')
            self.assertEqual(c.firmware, name)
            self.assertTrue(c.restarted)
            self.assertEqual(c.port, 'unknown')

    def test_pair(self):
        c = Codi.__new__(Codi)
        label = b'CODI:V1.1.1.16 R1.1.1.14\0\0'
        c.handle(2,struct.pack('>I',len(label))+label)
        self.assertEqual((c.firmware,c.resource),('V1.1.1.16','R1.1.1.14'))

    def test_orbit_negotiation(self):
        c = Codi.__new__(Codi)
        c.send = Mock()
        c.timeout_ms = 60000
        cmd = 0x434f4449
        with patch.dict(Codi.handle.__globals__, charging_now=lambda:True, wifi=lambda:(0,0)):
            c.handle(cmd)
            c.handle(cmd, b'ORBT\x04')
            c.send.assert_not_called()
            c.handle(cmd, b'ORBT\x01')
            c.send.assert_called_once_with(cmd,b'ORBT\x01\x01'+struct.pack('>I',60000))
            c.off_at = 35
            with patch('time.monotonic',return_value=30):
                c.handle(cmd,b'ORBT\x01')
                c.send.assert_called_with(cmd,b'ORBT\x01\x01'+struct.pack('>I',5000))

    def test_link_requires_recent_exchange(self):
        c = Codi.__new__(Codi)
        c.firmware = 'Cosmarchy-dev'
        c.wake_started = 100
        c.send = Mock(return_value=False)
        self.assertEqual(c.link_state('on', 102), 'waking')
        with patch.dict(Codi.handle.__globals__, charging_now=lambda:True), patch('time.monotonic',return_value=104):
            c.handle(0x434f4449, b'ORBT\x02')
            self.assertEqual(c.link_state('on',104), 'stale')
            c.send.return_value = True
            c.handle(0x434f4449, b'ORBT\x04')
            self.assertEqual(c.link_state('on',104), 'stale')
            c.handle(0x434f4449, b'ORBT\x02')
        self.assertEqual(c.link_state('on',133), 'responsive')
        self.assertEqual(c.link_state('on',134), 'stale')
        for state in ('off','sleeping','closed-lid','recovery'):
            self.assertEqual(c.link_state(state,200), 'unmonitored')
        c.firmware = 'V1.1.1.16'
        self.assertEqual(c.link_state('on',200), 'unmonitored')

    def test_partial_bytes_are_not_a_reply(self):
        c = Codi.__new__(Codi)
        c.fd, c.buf, c.last_rx = -1, b'', 0
        packet = b'X!X!' + struct.pack('>III',16,130,1)
        with patch('os.read', side_effect=[b'junk'+packet[:6], packet[6:]]):
            self.assertEqual(list(c.frames()), [])
            self.assertEqual(c.last_rx, 0)
            self.assertEqual(list(c.frames()), [(130,b'')])
            self.assertGreater(c.last_rx, 0)

    def test_persist_choice(self):
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as tmp, patch.dict(code['save_choice'].__globals__,
                                                      CHOICE=Path(tmp)/'cover'/'companion'):
            self.assertEqual(code['load_choice'](), 'cosmorca')
            code['save_choice']('cat')
            self.assertEqual(code['load_choice'](), 'cat')
            code['save_choice']('cosmorca')
            self.assertEqual(code['load_choice'](), 'cosmorca')
            with self.assertRaises(ValueError):
                code['save_choice']('other')
            self.assertEqual(code['load_choice'](), 'cosmorca')
            (Path(tmp)/'cover'/'companion').write_bytes(b'\xff')
            self.assertEqual(code['load_choice'](), 'cosmorca')

    def test_switch(self):
        c = Codi.__new__(Codi)
        c.send = Mock()
        c.companion = 'cosmorca'
        cmd = 0x434f4449
        c.handle(cmd, b'ORBT\x03')
        self.assertEqual(c.send.call_args.args[1][-1:], b'\x01')
        c.handle(cmd, b'PET\x00')
        self.assertIsNone(c.orbit_reply)
        c.handle(cmd, b'PET\x01')
        self.assertEqual(c.reported, 'cosmorca')
        self.assertIsNotNone(c.orbit_reply)
        self.assertEqual(c.send.call_count, 1)

    def test_orbit_closed(self):
        c = Codi.__new__(Codi)
        c.send = Mock()
        c.lid_closed = True
        with patch.dict(Codi.handle.__globals__, charging_now=lambda:False):
            c.handle(0x434f4449,b'ORBT\x02')
        c.send.assert_called_once_with(0x434f4449,b'ORBT\x02\x00'+struct.pack('>I',30000)+b'\x01')

    def test_stock_battery(self):
        c = Codi.__new__(Codi)
        c.send = Mock()
        with patch.dict(Codi.handle.__globals__, battery=lambda:(82,'Charging'), wifi=lambda:(0,0)):
            c.handle(41)
        c.send.assert_called_once_with(42,b'\x00R')

    def test_closed_during_sleep(self):
        c = Mock()
        with patch('os.path.exists', return_value=True), patch('builtins.open') as busy, patch('os.unlink'):
            Codi.cover(c, True)
        busy.assert_not_called()
        c._cover_on.assert_not_called()

    def test_sleep_during_lid_handshake(self):
        c = Mock(last_rx=0, firmware='Cosmarchy-dev')
        with patch('os.path.exists', side_effect=lambda _: c.pump.called):
            Codi._cover_on(c)
        c.reset.assert_not_called()
        c.wake.assert_called_once()

    def test_sleep_blocks_wake(self):
        m=Mock()
        with patch('os.path.exists',return_value=True):
            Codi.open_wake(m)
        m.wake.assert_not_called()
        m.keep_lit.assert_not_called()

if __name__=='__main__':
    unittest.main()
