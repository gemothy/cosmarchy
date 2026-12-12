#!/bin/bash
# Reference phone only. Never request actual sleep or start the hardware modem.
set -eu
unit=cosmarchy-cellular.service
for key in Before Conflicts; do
    systemctl show "$unit" --value -p "$key" | tr ' ' '\n' | grep -Fxq sleep.target
done
systemctl show systemd-suspend.service --value -p After | tr ' ' '\n' | grep -Fxq sleep.target
bench=$(mktemp -d /run/cell-sleep-XXXXXXXX)
worker=${bench##*/}
marker="$worker.target"
target=/run/systemd/system/$marker
test ! -e "$target"
cleanup() {
    systemctl stop "$marker" 2>/dev/null || :
    rm -f "$target"
    systemctl daemon-reload
    systemctl stop "$worker.service" 2>/dev/null || :
    rm -f "$bench"/{worker.py,ready,done,post,allow_net,state}
    rmdir "$bench"
}
trap cleanup EXIT
printf '[Unit]\nDescription=Inert LTE ordering test\n' > "$target"
systemctl daemon-reload
cat > "$bench/worker.py" <<'PY'
import json, runpy, signal, sys, time
from pathlib import Path
from unittest.mock import Mock

root = Path(__file__).parent
phase = sys.argv[1]
if phase == 'post':
    assert (root/'done').read_text() == 'closed'
    time.sleep(.3)
    (root/'post').write_text(str(time.monotonic_ns()//1000))
    sys.exit(0)

mod = runpy.run_path('/var/lib/cosmarchy/md1/cellular.py')
run = mod['run']
assert [x['ifname'] for x in json.loads(run('ip','-j','link').stdout)] == ['lo']
run('ip','link','add','ccmni0','type','veth','peer','name','peer0')
run('ip','link','set','peer0','up')
hw = Mock()
hw.m.PARAMS = root
hw.m.modem_trouble.return_value = None
hw.m.cereg_stat = mod['hw'].m.cereg_stat
signal.signal(signal.SIGTERM,mod['hw'].request_stop)

class Simulated:
    urc = []
    calls = []
    def cmd(self, cmd, *args, **kw):
        self.calls.append(cmd)
        if phase == 'starting' and cmd == 'AT+CEREG?':
            (root/'ready').touch()
            return 'OK',['+CEREG: 3,2']
        lines = {'AT+CEREG?':['+CEREG: 3,1'],
                 'AT+CGATT?':['+CGATT: 1'], 'AT+CSQ':['+CSQ: 12,0'],
                 'AT+CFUN?':['+CFUN: 4'],
                 'AT+EAPNACT=1,"connect","default",0':
                 ['+CGEV: ME PDN ACT 1','+EIF: 100, ifup, 1, 198.51.100.2, 0']}.get(cmd,[])
        self.urc.extend(lines)
        return 'OK',lines
    def lines(self, timeout):
        assert phase == 'online' and json.loads((root/'state').read_text())['online']
        assert 'ccmni0' in run('ip','route','show','default').stdout.decode()
        (root/'ready').touch()
        time.sleep(timeout)
        return []

at = Simulated()
connect = mod['connect']
connect.__globals__.update(hw=hw, state=root/'state')
try:
    connect(at,False)
except InterruptedError:
    assert 'AT+CFUN=4' in at.calls
    assert ('AT+EAPNACT=0,1' in at.calls) == (phase=='online')
    assert (root/'allow_net').read_text() == '0'
    assert not run('ip','route','show','default').stdout
    (root/'done').write_text('closed')
else:
    raise AssertionError('expected cancellation')
PY
for phase in starting online; do
    rm -f "$bench"/{ready,done,post}
    systemd-run --quiet --collect --unit="$worker" -p Type=exec \
        -p PrivateNetwork=yes -p PrivateDevices=yes -p RuntimeMaxSec=25 \
        -p "Before=$marker" -p "Conflicts=$marker" \
        -p "ExecStopPost=/usr/bin/python3 -I -B $bench/worker.py post" \
        /usr/bin/python3 -I -B "$bench/worker.py" "$phase"
    for i in {1..80}; do
        test ! -e "$bench/ready" || break
        sleep .1
    done
    test -f "$bench/ready"
    for key in After ConflictedBy; do
        systemctl show "$marker" --value -p "$key" | tr ' ' '\n' | grep -Fxq "$worker.service"
    done
    systemctl start "$marker"
    test -f "$bench/post"
    test "$(systemctl show "$marker" --value -p ActiveEnterTimestampMonotonic)" -ge "$(cat "$bench/post")"
    systemctl stop "$marker"
    test -f "$bench/done"
    if systemctl is-active --quiet "$worker.service"; then exit 1; fi
    echo "PASS $phase cancellation and post-stop completed before simulated sleep"
done
