"""Synthetic tests only. No SIM, carrier, camera or network."""
from pathlib import Path
from unittest.mock import Mock,patch
import runpy
import unittest
import socket

base=Path(__file__).resolve().parents[3]/'firmware'
activation=runpy.run_path(str(base/'esim/activation.py'))
install=runpy.run_path(str(base/'esim/install.py'))
transport=runpy.run_path(str(base/'md1/transport.py'))
example='LPA:1$mobile.example.org$TEST-001'
server=('mobile.example.org','192.0.2.1')
raw=dict(action='install-disabled',host=server[0],code=example,pin='')


class Activation(unittest.TestCase):
    def test_review(self):
        self.assertEqual(activation['request'](raw),(server[0],(example+'\n\n').encode()))
        self.assertEqual(activation['parse']('1$Mobile.Example.org$TEST-001')[1],example)
        with self.assertRaises(ValueError):
            activation['request'](dict(raw,host='elsewhere.example.org'))

    def test_require_pin(self):
        code=example+'$$1'
        self.assertEqual(activation['request'](dict(raw,code=code,pin='0123'))[1],
                         (code+'\n0123\n').encode())
        for bad in ['', '12\n34','١٢٣٤','1'*33,'+1234']:
            with self.assertRaises(ValueError):
                activation['parse'](code,bad)

    def test_bad_codes_never_contact_carrier(self):
        env=install['install'].__globals__
        with patch.dict(env,public_server=Mock()) as g:
            for bad in ['','LPA:2$host.org$x','LPA:1$local$x',example+'$1.2.3',example+'$$2',
                        example+'$$1$extra',example+'\n',example+'?x','LPA:1$127.0.0.1$test',
                        'LPA:1$host.org:443$x','LPA:1$user@host.org$x','LPA:1$a.org/$x',
                        'LPA:1$host.org$', 'LPA:1$host.org$'+'x'*256,'LPA:1$a..org$x']:
                self.assertEqual(install['install'](dict(raw,code=bad)),'invalid')
            self.assertEqual(install['install'](dict(raw,action='enable')),'invalid')
            self.assertEqual(install['install'](dict(raw,unknown=True)),'invalid')
            g['public_server'].assert_not_called()

    @patch('socket.create_connection')
    @patch('socket.getaddrinfo')
    def test_no_local_network(self,resolve,connect):
        for ip in ['127.0.0.1','169.254.1.1','10.0.0.1','224.0.0.1','192.168.1.1']:
            resolve.return_value=[(socket.AF_INET,1,6,'',(ip,443))]
            self.assertEqual(install['install'](raw),'network')
        connect.assert_not_called()

    def test_transport_inventory_stays_read_only(self):
        with self.assertRaises(ValueError):
            transport['read_lpac']('lpac',None,('install-stdin',))


def profiles(*entries):
    return dict(code=0,data=[dict(iccid=k,profileClass=c,profileState=s) for k,c,s in entries])


class Install(unittest.TestCase):
    def setUp(self):
        self.old=('fixture-a','test','disabled')
        self.new=('fixture-b','operational','disabled')
        self.success=dict(code=0,data=dict(seqNumber=42))

    def exercise(self,after,receipt):
        exchange=Mock(side_effect=[profiles(self.old),self.success,after,receipt])
        status=install['provision'](None,exchange,server,b'fake\n\n')
        commands=[c.args[2] for c in exchange.call_args_list]
        self.assertEqual(commands[:3],[('profile','list'),('install-stdin',),('profile','list')])
        self.assertEqual(exchange.call_args_list[1].kwargs,dict(server=server,secret=b'fake\n\n'))
        self.assertNotIn('fake',repr(commands))
        return status,commands[3:]

    def test_only_own_receipt(self):
        self.assertEqual(self.exercise(profiles(self.old,self.new),dict(code=0)),
                         ('installed',[('notification','process','42')]))

    def test_no_automatic_retry(self):
        for failure in (TimeoutError(),dict(code=-1),OSError()):
            self.assertEqual(self.exercise(profiles(self.old,self.new),failure)[0],'pending')

    def test_unexpected_inventory(self):
        for after in (profiles(self.old),profiles(self.new),profiles(self.old,('b','operational','enabled')),
                      profiles(self.old,('b','test','disabled'))):
            self.assertEqual(self.exercise(after,None),('check',[]))

    def test_missing_sequence(self):
        self.success['data']['seqNumber']=None
        self.assertEqual(self.exercise(profiles(self.old,self.new),None),('pending',[]))

    def test_partial_write_no_retry(self):
        exchange=Mock(side_effect=[profiles(self.old),TimeoutError()])
        with self.assertRaises(TimeoutError):
            install['provision'](None,exchange,server,b'test')
        self.assertEqual(exchange.call_count,2)
