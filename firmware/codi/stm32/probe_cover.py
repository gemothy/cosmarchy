"""Cosmo reference unit only. Listen for the IAP banner. Never send a byte."""
import os, termios, fcntl, subprocess, time, select, re, sys, signal
from pathlib import Path
import gpiod
from gpiod.line import Direction, Value
def check(flag, msg):
    if not flag:
        raise RuntimeError(msg)
def run(*cmd):
    return subprocess.check_output(cmd,text=True,timeout=15).strip()
def status():
    return run('runuser','-u','cosmo','--','/usr/local/bin/cosmarchy-cover','status')
def idle():
    check(not any(Path('/run/cosmo-cover.'+k).exists() for k in ('sleeping','busy')), 'cover busy')
    check(Path('/sys/bus/i2c/devices/3-0025/hdmi').read_text().strip()=='0','HDMI attached')
    check([p.read_text().strip() for p in Path('/sys/class/usb_role').glob('*/role')]==['device'],'USB host')
def verify(s):
    check('firmware=V1.1.1.16 resource=R1.1.1.14' in s and 'requested=on charging=True' in s,'not the reference state')
def stop(*args):
    raise InterruptedError('interrupted')
def receive(fd):
    data=bytearray()
    end=time.monotonic()+4
    while time.monotonic()<end and len(data)<8192:
        if select.select([fd],[],[],0.1)[0]:
            try:
                data.extend(os.read(fd,512))
            except BlockingIOError:
                pass
    return bytes(data)
def probe(fd):
    # Stock updater uses the download request line across reset, at 230400.
    cfg=termios.tcgetattr(fd)
    cfg[0]=cfg[1]=cfg[3]=0
    cfg[2]=termios.CS8|termios.CREAD|termios.CLOCAL
    cfg[4]=cfg[5]=termios.B230400
    cfg[6][termios.VMIN]=1
    cfg[6][termios.VTIME]=0
    termios.tcsetattr(fd,termios.TCSANOW,cfg)
    termios.tcflush(fd,termios.TCIFLUSH)
    idle()
    low=gpiod.LineSettings(direction=Direction.OUTPUT,output_value=Value.INACTIVE)
    with gpiod.request_lines('/dev/gpiochip0',consumer='cosmo-rx-check',config={77:low,80:low}) as pins:
        def pulse():
            pins.set_value(77,Value.ACTIVE)
            time.sleep(1)
            pins.set_value(77,Value.INACTIVE)
        try:
            pins.set_value(80,Value.ACTIVE)
            time.sleep(0.5)
            pulse()
            banner=receive(fd)
        finally:
            signal.signal(signal.SIGTERM,signal.SIG_IGN)
            pins.set_value(80,Value.INACTIVE)
            time.sleep(0.1)
            pulse()
            time.sleep(4)
            pins.reconfigure_lines({77:low,80:gpiod.LineSettings(direction=Direction.INPUT)})
    print('Received',len(banner),'bytes in download mode',flush=True)
    for line in banner.splitlines():
        if re.search(rb'(?i)menu|download|upload|execute|stm32|ymodem|iap|application|firmware|flash|option|choice',line):
            print(re.sub(rb'[^ -~]',b'',line)[:100].decode('ascii'),flush=True)
    return bool(re.search(rb'(?i)download',banner) and re.search(rb'(?i)menu|ymodem|iap|application',banner))
def main():
    check(os.getuid()==0 and os.uname().release=='6.18.58-cosmo','wrong system')
    check(Path('/sys/firmware/devicetree/base/model').read_bytes()==b'MT6771V/CT\0','wrong board')
    idle()
    verify(status())
    check(run('systemctl','is-active','cosmo-cover')=='active','missing daemon')
    signal.signal(signal.SIGTERM,stop)
    try:
        run('systemctl','stop','cosmo-cover')
        check(subprocess.run(['fuser','/dev/ttyS1']).returncode==1,'tty in use')
        fd=os.open('/dev/ttyS1',os.O_RDONLY|os.O_NOCTTY|os.O_NONBLOCK)
        try:
            fcntl.ioctl(fd,termios.TIOCEXCL)
            result=probe(fd)
        finally:
            fcntl.ioctl(fd,termios.TIOCNXCL)
            os.close(fd)
    finally:
        run('systemctl','start','cosmo-cover')
        time.sleep(6)
        state=status()
        print('Restored',state,flush=True)
        verify(state)
    check(result,'no recognizable IAP menu')
if __name__=='__main__':
    main()
