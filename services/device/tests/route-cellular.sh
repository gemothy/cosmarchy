#!/bin/bash
# On the reference system only. Use two virtual links and a simulated modem.
set -eu
ns=cell-bench-$$
ip netns add "$ns"
trap 'ip netns del "$ns"' EXIT
ip -n "$ns" link add ccmni0 type veth peer name peer0
ip -n "$ns" link add wlan0 type veth peer name peer1
for link in peer0 peer1 wlan0; do ip -n "$ns" link set "$link" up; done
ip -n "$ns" addr add 192.0.2.1/24 dev wlan0
ip -n "$ns" route add default dev wlan0 metric 600
ip netns exec "$ns" python3 -I -B - <<'PY'
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

mod=runpy.run_path('/var/lib/cosmarchy/md1/cellular.py')
run=mod['run']
def route():
    return json.loads(run('ip','-j','route','get','203.0.113.1').stdout)[0]['dev']

assert route()=='wlan0'
assert set(json.loads(run('ip','-j','link','show','dev','ccmni0').stdout)[0]['flags']).isdisjoint({'UP'})
class Modem:
    urc=[]
    commands=[]
    def cmd(self,cmd,*args,**kwargs):
        self.commands.append(cmd)
        lines={'AT+CEREG?':['+CEREG: 3,1,"1234","12345678",7'],
               'AT+CGATT?':['+CGATT: 1'],'AT+CSQ':['+CSQ: 12,0'],
               'AT+CFUN?':['+CFUN: 4'],
               'AT+EAPNACT=1,"connect","default",0':['+CGEV: ME PDN ACT 1','+EIF: 100, ifup, 1, 198.51.100.1, 0']}.get(cmd,[])
        self.urc.extend(lines)
        return 'OK',lines
    def lines(self,timeout):
        if 'AT+CSQ' not in self.commands:
            raise AssertionError('unexpected read')
        assert json.loads(state.read_text())['signal']==12
        assert route()=='wlan0'
        run('ip','link','set','wlan0','down')
        assert route()=='ccmni0'
        run('ip','link','set','wlan0','up')
        run('ip','route','add','default','dev','wlan0','metric','600')
        assert route()=='wlan0'
        return ['+CEREG: 5']

with TemporaryDirectory() as root:
    state=Path(root)/'state'
    hw=Mock()
    hw.m.PARAMS=root
    hw.m.modem_trouble.return_value=None
    hw.m.cereg_stat=mod['hw'].m.cereg_stat
    at=Modem()
    fn=mod['connect']
    with patch.dict(fn.__globals__,hw=hw,state=state):
        try:
            fn(at,False)
        except RuntimeError as exc:
            assert 'registration or bearer lost' in str(exc),str(exc)
        else:
            raise AssertionError('roaming ignored')
    assert 'AT+CFUN=4' in at.commands and 'AT+EAPNACT=0,1' in at.commands
    assert (Path(root)/'allow_net').read_text()=='0'
    assert route()=='wlan0'
    assert not run('ip','route','show','dev','ccmni0').stdout
    print('PASS virtual Wi-Fi preference, cellular fallback, Wi-Fi recovery and roaming teardown')
PY
