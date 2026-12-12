from pathlib import Path
import unittest
from unittest.mock import Mock,patch
import runpy
phone=runpy.run_path(str(Path(__file__).resolve().parents[3]/'firmware/md1/phone.py'))


class Voice(unittest.TestCase):
    def setUp(self):
        self.actions=[]
        self.at=Mock()
        self.at.urc=[]
        self.line=phone['Line'](self.at,lambda phase,sec,token,caller:self.actions.append(phase))
        self.current=[]
        def reply(cmd,*args,**kwargs):
            if cmd=='AT+CLCC': return 'OK',self.current
            if cmd in ('AT+CHUP','ATH'): self.current=[]
            return 'OK',[]
        self.at.cmd.side_effect=reply

    def test_reject_control_sequences(self):
        for number in ['911','112','+911','*123#','*58259;','123\rATH','*58259\n']:
            self.line.command('dial '+number)
        self.at.cmd.assert_not_called()

    def test_outgoing(self):
        with patch.dict(phone['cell'],home=Mock()):
            self.line.command('dial *58259')
        self.at.cmd.assert_called_with('AT+CLCC',3,quiet=True)
        for code in (3,0):
            self.current=[f'+CLCC: 1,0,{code},0,0']
            self.line.refresh()
        self.line.command('end')
        self.assertEqual(self.actions,['ready','dialing','ringing','active','ending','ended'])

    def test_answer_requires_incoming(self):
        self.line.command('answer')
        self.at.cmd.assert_not_called()
        self.current=['+CLCC: 1,1,4,0,0,"5555555555",129']
        self.line.refresh()
        self.assertEqual(self.actions[-1],'incoming')
        self.line.command('answer')
        self.at.cmd.assert_any_call('ATA',8,quiet=True)
        self.line.command('end')
        self.assertEqual(self.actions[-1],'ended')

    def test_incoming_id(self):
        ring='+CLCC: 1,1,4,0,0,"14165550142",145'
        self.current=[ring]
        self.line.refresh()
        self.assertEqual(self.line.last[2],'+14165550142')
        self.at.urc=['+CLIP: "",129,,,,1']
        self.line.refresh()
        self.at.urc.clear()
        self.line.refresh()
        self.assertEqual(self.line.last[2],'P')
        token=self.line.token
        self.current=[ring.replace(': 1',': 2')]
        self.line.refresh()
        self.assertNotEqual(token,self.line.token)
        self.assertEqual(self.line.last[2],'+14165550142')
        for row in [ring+',,0,2',ring.replace('1416','+x'),ring.replace(',4,',',0,')]:
            self.current=[row]
            self.line.refresh()
            self.assertEqual(self.line.last[2],'')

    def test_new_index_same_display_republishes_token(self):
        for index in (1,2):
            self.current=[f'+CLCC: {index},1,4,0,0']
            self.line.refresh()
        self.assertEqual(self.actions,['ready','incoming','incoming'])

    def test_disconnect(self):
        self.current=['+CLCC: 1,0,0,0,0']
        self.line.refresh()
        self.current=[]
        self.line.refresh()
        self.assertEqual(self.actions[-1],'ended')

    def test_cover_requires_current_token(self):
        self.current=['+CLCC: 1,1,4,0,0']
        self.line.refresh()
        token=self.line.token
        self.line.command('cover:0:answer')
        self.assertNotIn('ATA',[c.args[0] for c in self.at.cmd.call_args_list])
        self.line.command(f'cover:{token}:answer')
        self.at.cmd.assert_any_call('ATA',8,quiet=True)
        self.current=['+CLCC: 1,1,0,0,0']
        self.line.refresh()
        self.line.command(f'cover:{token}:end')
        self.assertEqual(self.line.phase,'active')
        self.line.command(f'cover:{self.line.token}:end')
        self.assertEqual(self.line.phase,'ended')


class CoverBridge(unittest.TestCase):
    def setUp(self):
        self.code=runpy.run_path(str(Path(__file__).resolve().parents[1]/'usr/local/sbin/cosmo-cover'))
        self.host=self.code['Codi'].__new__(self.code['Codi'])
        self.host.send=Mock(return_value=True)
        self.frame=b'\x01\x12\x34\x56\x78\0\0'
        self.env=self.code['call_gesture'].__globals__

    def test_snapshot_rejects_bad_identity(self):
        with patch.dict(self.env,glob=Mock(),Path=Mock()):
            self.env['glob'].glob.return_value=['/mock/cover']
            path=self.env['Path'].return_value
            path.stat.return_value.st_uid=0
            for suffix in [b'P',b'+14165550142',b'123456789012345',b'1234567890123456',b'++123',b'1\n']:
                path.read_bytes.return_value=self.frame+suffix
                expected=suffix if suffix in (b'P',b'+14165550142',b'123456789012345') else b''
                self.assertEqual(self.code['call_snapshot']()[1],self.frame+expected)
            path.read_bytes.return_value=b'\x02'+self.frame[1:]+b'123'
            self.assertEqual(len(self.code['call_snapshot']()[1]),7)

    def test_identity_requires_v2(self):
        self.host.firmware='Cosmarchy-dev'
        frame=self.frame+b'+14165550142'
        with patch.dict(self.env,call_snapshot=lambda:(Path('/mock'),frame)):
            for t,version,expected in [(1,b'V1',self.frame),(2,b'V2',frame)]:
                self.host.handle(self.code['CALL'],version)
                self.host.sync_call(t)
                self.host.send.assert_called_with(self.code['CALL'],expected)

    def test_negotiate_and_clear(self):
        with patch.dict(self.env, call_snapshot=lambda:(Path('/mock'), self.frame)):
            self.host.sync_call(3)
            self.host.send.assert_not_called()
            self.host.firmware='Cosmarchy-dev'
            self.host.handle(self.code['CALL'],b'V1')
            self.host.sync_call(4)
            self.host.send.assert_called_once_with(self.code['CALL'],self.frame)
        with patch.dict(self.env,call_snapshot=lambda:(None,bytes(7))):
            self.host.sync_call(6)
            self.host.send.assert_called_with(self.code['CALL'],bytes(7))
            self.assertFalse(self.host.showing_call)

    @patch('socket.socket')
    def test_token_and_direction(self, sock):
        with patch.dict(self.env,call_snapshot=lambda:(Path('/mock'),self.frame)):
            action=self.code['call_gesture']
            action(self.frame[1:5]+b'\x03')
            action(b'1234\x01')
            action(b'\0')
            sock.assert_not_called()
            action(self.frame[1:5]+b'\x01')
            sock.return_value.__enter__.return_value.sendto.assert_called_once_with(
                b'cover:305419896:answer','/mock/control')
            self.frame=b'\x02'+self.frame[1:]
            action(self.frame[1:5]+b'\x01')
            self.assertEqual(sock.call_count,1)


class HandsetLifecycle(unittest.TestCase):
    def test_lid_hold(self):
        bus=Mock()
        inhibit=bus.SystemBus.return_value.get_object.return_value.Inhibit
        inhibit.return_value.take.return_value=81
        power=phone['CallPower']()
        with patch.dict('sys.modules',dbus=bus),patch('os.close') as close:
            for phase in ('ready','dialing','ringing','active','ending'):
                power.update(phase)
            inhibit.assert_called_once()
            close.assert_not_called()
            power.update('ended')
            power.update('off')
            close.assert_called_once_with(81)

    def test_remote_hangup_during_poll(self):
        at=phone['PhoneAT'].__new__(phone['PhoneAT'])
        at.fd=1
        at.urc=[]
        at.lines=Mock(side_effect=[['NO CARRIER'],['OK'],['+CFUN: 4','OK']])
        with patch('os.write'):
            self.assertEqual(phone['calls'](at),[])
            self.assertEqual(at.cmd('AT+CFUN?',quiet=True),('OK',['+CFUN: 4']))


class RaceTests(unittest.TestCase):
    def test_changed_caller_during_gesture(self):
        for action in ('answer','end'):
            at=Mock(urc=[])
            ring='+CLCC: 1,1,4,0,0,"14165550142",145'
            at.cmd.side_effect=[('OK',[ring]),('OK',[ring.replace('142','143')])]
            line=phone['Line'](at,Mock())
            line.refresh()
            old=line.token
            line.command(f'cover:{old}:{action}')
            self.assertNotEqual(line.token,old)
            self.assertEqual(line.last[2],'+14165550143')
            self.assertEqual([c.args[0] for c in at.cmd.call_args_list],['AT+CLCC']*2)

    def test_incoming_after_hangup(self):
        at=Mock(urc=[])
        active=('OK',['+CLCC: 1,0,0,0,0'])
        ring=('OK',['+CLCC: 1,1,4,0,0'])
        at.cmd.side_effect=[active,active,('OK',[]),ring,ring]
        line=phone['Line'](at,Mock())
        line.refresh()
        line.command('end')
        self.assertEqual(line.phase,'incoming')
        self.assertNotIn('ATH',[c.args[0] for c in at.cmd.call_args_list])

    def test_busy_terminators(self):
        at=phone['PhoneAT'].__new__(phone['PhoneAT'])
        at.fd=1
        at.urc=[]
        for result in ('BUSY','NO ANSWER','NO DIALTONE','NO CARRIER'):
            at.lines=Mock(side_effect=[[result],[result,'OK']])
            with patch('os.write'):
                self.assertEqual(at.cmd('ATD*58259;',quiet=True),(result,[]))
                self.assertEqual(phone['calls'](at),[])
