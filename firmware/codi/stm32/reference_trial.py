"""Supervised NT36672 trial only. Requires the private, root-owned reference bundle.
Run in the phone's sleep-inhibited system service. No writes to external resources.
"""
import fcntl
import hashlib
import os
from pathlib import Path
import signal
import subprocess
import sys
import termios
import time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
STOCK=ROOT/'stock' if (ROOT/'stock').is_dir() else Path('/var/lib/cosmarchy/cover/reference-stock/stock')
if os.getuid()!=0 or any(p.stat().st_uid or p.stat().st_mode & 0o022 for p in (ROOT,HERE,STOCK)):
    raise SystemExit('requires a private reference installation')
sys.path.insert(0,str(HERE))
from probe_cover import check, run, status, verify, idle, receive, gpiod, Direction, Value
from check_stock import check as verify_pair, FILES
from iap import Wire, internal
from transport import TransferError

VERSION='firmware=V1.1.1.16 resource=R1.1.1.14'
APP='Cosmo_firmware-stem_ospi2_1_1_1_16.bin'
CANDIDATE='d1af6c95f76e56c6491e2ad8cba93e1d8b9dc8a19891fec1d9ff2c650ba803d1'
COMPANIONS='b81600f0dd1633c771bcf657a1e1e2307f181ff0e97cfb9e5cbf69d3f0d2e48f'
CALLS='d7a58088c2e856cf56c56c49c17d5949edeec117a9e013978783c850dff0f9c3'
CALLER_ID='30e57b3bc8e9ceaf0697ada40bc742e41217fc0c1034a4b2f5941094582593b0'
PLAY='e212ec809dcb5fa154c1cbc3a62a8bef52132cc592df762f90fb0c9153c7c432'
GUARD='151b196767b5c49775d26a0067d29065d63cdabcc6230b802be477d07592eb74'
PASS=ROOT/'stock-restored'
def power():
    idle()
    check(any(int(p.read_text())>=45 for p in Path('/sys/class/power_supply').glob('*/capacity')),'battery too low')
    check(any(p.read_text().strip() in ('Charging','Full') for p in Path('/sys/class/power_supply').glob('*/status')),'connect power')

def serial_mode(fd):
    cfg=termios.tcgetattr(fd)
    cfg[0]=cfg[1]=cfg[3]=0
    cfg[2]=termios.CS8|termios.CREAD|termios.CLOCAL
    cfg[4]=cfg[5]=termios.B230400
    cfg[6][termios.VMIN]=1
    cfg[6][termios.VTIME]=0
    termios.tcsetattr(fd,termios.TCSANOW,cfg)
    termios.tcflush(fd,termios.TCIOFLUSH)

def program(name,data,stock):
    # On an ambiguous transfer, return to IAP before any application can run.
    # Only a pinned stock image can be attempted as a fallback.
    run('systemctl','stop','cosmo-cover')
    dirty=False
    try:
        check(subprocess.run(['fuser','/dev/ttyS1']).returncode==1,'UART busy')
        fd=os.open('/dev/ttyS1',os.O_RDWR|os.O_NOCTTY|os.O_NONBLOCK)
        try:
            fcntl.ioctl(fd,termios.TIOCEXCL)
            serial_mode(fd)
            low=gpiod.LineSettings(direction=Direction.OUTPUT,output_value=Value.INACTIVE)
            with gpiod.request_lines('/dev/gpiochip0',consumer='cosmo-internal',config={77:low,80:low}) as pins:
                def reset(iap):
                    pins.set_value(80,Value.ACTIVE if iap else Value.INACTIVE)
                    time.sleep(0.5)
                    pins.set_value(77,Value.ACTIVE)
                    time.sleep(1)
                    termios.tcflush(fd,termios.TCIOFLUSH)
                    pins.set_value(77,Value.INACTIVE)
                try:
                    power()
                    for attempt in range(2):
                        reset(True)
                        banner=receive(fd)
                        pins.set_value(80,Value.INACTIVE)
                        print('IAP banner',len(banner),'bytes. Target',name,flush=True)
                        if not dirty:
                            power()
                        link=Wire(fd, paced=True)
                        def send(data):
                            nonlocal dirty
                            if len(data)>1:
                                dirty=True
                            Wire.send(link,data)
                        link.send=send
                        try:
                            result=internal(link,banner,name,data,
                                lambda i,n:print('ACK',i,'of',n,flush=True))
                            print('End ACK. Reply:',repr(result[:180]),flush=True)
                            time.sleep(2)
                            dirty=False
                            break
                        except (TransferError,OSError) as e:
                            print('Interrupted',str(e),flush=True)
                            if not dirty or attempt:
                                raise
                            print('Returning to IAP and retrying with stock only',flush=True)
                            name,data=APP,stock
                finally:
                    reset(dirty)
                    time.sleep(4)
                    pins.set_value(80,Value.INACTIVE)
                    pins.reconfigure_lines({77:low,80:gpiod.LineSettings(direction=Direction.INPUT)})
        finally:
            fcntl.ioctl(fd,termios.TIOCNXCL)
            os.close(fd)
    finally:
        if not dirty:
            run('systemctl','start','cosmo-cover')
        else:
            print('INCOMPLETE. Remain in IAP with cover service stopped. Stock repair required.',flush=True)
    return name

def boot_check(name):
    time.sleep(7)
    for wait in (0,22):
        time.sleep(wait)
        s=status()
        print('Controller',s,flush=True)
        check('route_requested=usb' in s,'route unavailable')
        age=next(v.split('=')[1] for v in s.split() if v.startswith('last_rx_seconds='))
        check(age.isdigit() and int(age)<22,'stale controller')
        if name==APP:
            verify(s)
        else:
            check('firmware=Cosmarchy-dev resource=none' in s and 'requested=on' in s,'trial failed')

def main():
    check(len(sys.argv)==2 and sys.argv[1] in ('stock','trial','repair','rollback','upright','companions','calls','callerid','guard','play'),'invalid action')
    action=sys.argv[1]
    check(os.uname().release=='6.18.58-cosmo' and Path('/sys/firmware/devicetree/base/model').read_bytes()==b'MT6771V/CT\0','wrong unit')
    check(Path('/sys/firmware/devicetree/base/modem@10014000/compatible').read_bytes()==b'cosmo,mt6771-md1-draft\0','unexpected DT')
    check('cosmarchy-iap' in Path('/proc/self/cgroup').read_text(),'requires supervised unit')
    power()
    verify_pair(STOCK,'V1.1.1.16','R1.1.1.14')
    stock=(STOCK/APP).read_bytes()
    check(hashlib.sha256(stock).hexdigest()==FILES[APP][1],'stock mismatch')
    name,data=APP,stock
    if action in ('stock','trial'):
        verify(status())
    if action=='upright':
        s=status()
        check('firmware=Cosmarchy-dev resource=none' in s and 'requested=on charging=True' in s,'expected active trial')
        check(hashlib.sha256((ROOT/'orbit-watch.bin').read_bytes()).hexdigest()=='c5c13aae7b3eb9e1dc15d4f6a20a1e15542a496ff4e05c6b35589d64d5238e58','first trial missing')
    if action=='play':
        s=status()
        check('firmware=Cosmarchy-dev resource=none' in s and 'requested=on charging=True' in s
              and 'link=responsive' in s and 'selectable=1 calls=1 callerid=1' in s,'expected active call display')
        check(not Path('/dev/wwan0at0').exists(),'modem active')
        check(hashlib.sha256((ROOT/'orbit-guard-fw.bin').read_bytes()).hexdigest()==GUARD,'guard backup missing')
        check(PASS.read_text()==FILES[APP][1],'stock rehearsal missing')
        data=(ROOT/'orbit-play-fw.bin').read_bytes()
        check(hashlib.sha256(data).hexdigest()==PLAY,'wrong wink build')
        name='Cosmo_firmware-orbit.bin'
    if action=='guard':
        s=status()
        check('firmware=Cosmarchy-dev resource=none' in s and 'requested=on charging=True' in s
              and 'link=responsive' in s and 'selectable=1 calls=1 callerid=1' in s,'expected caller ID build')
        check(not Path('/dev/wwan0at0').exists(),'modem active')
        check(hashlib.sha256((ROOT/'orbit-id-fw.bin').read_bytes()).hexdigest()==CALLER_ID,'caller ID backup missing')
        check(PASS.read_text()==FILES[APP][1],'stock rehearsal missing')
        data=(ROOT/'orbit-guard-fw.bin').read_bytes()
        check(hashlib.sha256(data).hexdigest()==GUARD,'wrong guard build')
        name='Cosmo_firmware-orbit.bin'
    if action=='callerid':
        s=status()
        check('firmware=Cosmarchy-dev resource=none' in s and 'requested=on charging=True' in s
              and 'link=responsive' in s and 'selectable=1 calls=1 callerid=0' in s,'expected active call build')
        check(hashlib.sha256((ROOT/'orbit-calls.bin').read_bytes()).hexdigest()==CALLS,'call backup missing')
        check(PASS.read_text()==FILES[APP][1],'stock rehearsal missing')
        data=(ROOT/'orbit-id-fw.bin').read_bytes()
        check(hashlib.sha256(data).hexdigest()==CALLER_ID,'wrong caller ID build')
        name='Cosmo_firmware-orbit.bin'
    if action=='calls':
        s=status()
        check('firmware=Cosmarchy-dev resource=none' in s and 'requested=on charging=True' in s
              and 'link=responsive' in s and 'selectable=1 calls=0' in s,'expected active companion build')
        check(hashlib.sha256((ROOT/'orbit-companions.bin').read_bytes()).hexdigest()==COMPANIONS,'companion backup missing')
        check(PASS.read_text()==FILES[APP][1],'stock rehearsal missing')
        data=(ROOT/'orbit-calls.bin').read_bytes()
        check(hashlib.sha256(data).hexdigest()==CALLS,'wrong call build')
        name='Cosmo_firmware-orbit.bin'
    if action=='companions':
        s=status()
        check('firmware=Cosmarchy-dev resource=none' in s and 'requested=on charging=True' in s
              and 'link=responsive' in s and 'selectable=0' in s,'expected active cat build')
        check(hashlib.sha256((ROOT/'orbit-upright.bin').read_bytes()).hexdigest()==CANDIDATE,'cat backup missing')
        check(PASS.read_text()==FILES[APP][1],'stock rehearsal missing')
        data=(ROOT/'orbit-companions.bin').read_bytes()
        check(hashlib.sha256(data).hexdigest()==COMPANIONS,'wrong companion build')
        name='Cosmo_firmware-orbit.bin'
    if action in ('trial','upright'):
        check(PASS.read_text()==FILES[APP][1],'stock rehearsal missing')
        data=(ROOT/'orbit-upright.bin').read_bytes()
        check(hashlib.sha256(data).hexdigest()==CANDIDATE,'wrong build')
        name='Cosmo_firmware-orbit.bin'
    if action=='stock':
        PASS.unlink(missing_ok=True)
    actual=program(name,data,stock)
    try:
        boot_check(actual)
    except Exception:
        if actual!=APP:
            print('Trial unresponsive, automatically restoring stock',flush=True)
            boot_check(program(APP,stock,stock))
        raise
    check(actual==name,'fallback stock installed')
    if action in ('stock','repair'):
        PASS.write_text(FILES[APP][1])
    print('Verified',action,flush=True)

if __name__=='__main__':
    main()
