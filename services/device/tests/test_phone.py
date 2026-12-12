from pathlib import Path
import unittest
from unittest.mock import Mock,patch
import runpy
phone=runpy.run_path(str(Path(__file__).resolve().parents[3]/'firmware/md1/phone.py'))


class Voice(unittest.TestCase):
    def setUp(self):
        self.actions=[]
        self.at=Mock()
        self.line=phone['Line'](self.at,lambda phase,sec,token:self.actions.append(phase))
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
