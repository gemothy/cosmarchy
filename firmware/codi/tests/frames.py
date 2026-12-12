"""Feed the Linux service's real packet encoder into the MCU UI replay."""
import runpy, struct, sys
from pathlib import Path
from unittest.mock import Mock, mock_open, patch

service = Path(__file__).resolve().parents[3]/'services/device/usr/local/sbin/cosmo-cover'
Codi = runpy.run_path(str(service))['Codi']
host = Codi.__new__(Codi)
host.fd = -1
host.drained = lambda: True
env = Codi.handle.__globals__
emit = sys.stdout.buffer.write
def check(ms, lit=True, charge=True, touch=False, reacting=False, key=False):
    # Start near the 32-bit MCU tick rollover.
    emit(b'T' + struct.pack('>I4B', (0xfffff000 + ms) & 0xffffffff, touch+2*key, lit, charge, reacting))

def refresh(charging, left=None, closed=False):
    host.lid_closed = closed
    host.timeout_ms = 30000 if closed else 60000
    host.off_at = left
    with patch.dict(env, charging_now=lambda:charging, battery=lambda:(75,'Unknown'),
                    wifi=lambda:(0,0)), patch('time.monotonic',return_value=0):
        if closed:
            # Exercise the actual lid path. Emulate only the GPIO, serial
            # receive window, busy marker and external status providers.
            host.firmware = 'Cosmarchy-dev'
            host.last_rx = 1
            host.wake = Mock()
            host.pump = Mock()
            host.reset = Mock()
            with patch.dict(env, open=mock_open(), bluetooth=lambda:0,
                            powersaver=lambda:0, flight=lambda:0), patch('os.unlink'):
                host.cover(True)
            host.wake.assert_called_once()
            host.reset.assert_not_called()
        else:
            host.keep_lit()
        host.handle(130)
        host.handle(0x434f4449,b'ORBT\x03')

def send(fd,data):
    assert fd == -1
    emit(b'P'+data)
    return len(data)

with patch('os.path.exists',return_value=False), patch('os.write',send):
    check(0,False,False)
    refresh(True)
    emit(b'C'+bytes([1]))
    host.companion = 'cat'
    refresh(True)
    emit(b'C'+bytes([0]))
    host.companion = 'cosmorca'
    refresh(True)
    emit(b'C'+bytes([1]))
    for ms in range(0,120000,100):
        if ms and ms%20000 == 0:
            refresh(True)
        check(ms)
    check(120000,touch=True,reacting=True)
    refresh(True)
    check(120100,touch=True,reacting=True)
    check(120950,touch=True,reacting=True)
    check(121000,touch=True)
    check(122500)
    refresh(False,30)
    check(142500,charge=False)
    refresh(False,10)
    check(152400,charge=False)
    check(152500,False,False)
    refresh(True)
    check(152600)
    host.cover(False)
    check(152700,False)
    refresh(True)
    check(152800)
    check(212700,False)
    check(212800,False,key=True)
    check(212900,False,key=True)
    refresh(True,closed=True)
    emit(b'C'+bytes([1]))
    host.companion = 'cat'
    check(213000)
    check(242900,False)
    check(243000,False,key=True)
    check(243010,False)
    check(243100,False)
    check(243200,False,key=True)
    check(243240,key=True)
    check(273240,False,key=True)
    host.cover(False)
    check(273300,False)
    check(273400,False,key=True)
    check(273500,False,key=True)
    # Resume while the lid is open and verify the host reclaims the key.
    refresh(True)
    emit(b'C'+bytes([0]))
    check(273600)
    check(333500,False)
    check(333600,False,key=True)
    check(333650,False,key=True)
