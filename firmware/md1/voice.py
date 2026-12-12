# SPDX-License-Identifier: GPL-2.0-only
"""Handset route for the reference Cosmo. No samples pass through Python.

Speech protocol, mixer settings and PCM setup adapted from atzandrew/cosmo-linux618
cc03e07b5be3d1e756fa98dbf076eeb9add35590 rootfs/usr/local/sbin/cosmo-voice.
"""
import ctypes
import json
import os
from pathlib import Path
import pwd
import re
import select
import struct
import subprocess
import time

DEV='/dev/ccci_aud'
PCM_NAME='hw:CARD=cosmo,DEV=7'
RATE=8000
RATE_ENUM=0
CH_TX=5

SPH_ON, SPH_OFF, SPH_DEV_CHANGE = 0x2F20, 0x2F21, 0x2F2B
SPH_INFO_TYPE = 25
APP_NORMAL = 0

# modem notification -> answer (SPEECH-PROTOCOL.md 2.1; EM_DATA_REQUEST is
# answered at most every 10 s, as the q25 prior art does)
ACKS = {0xAFA0: 0x2FA0, 0xAF70: 0x2F70, 0xAF75: 0x2F75, 0xAF78: 0x2F78, 0xAF90: 0x2F90}
ROUTES = ["ADDA_DL_CH1 PCM_2_CAP_CH1", "ADDA_DL_CH2 PCM_2_CAP_CH1",
          "PCM_2_PB_CH1 ADDA_UL_CH1", "PCM_2_PB_CH2 ADDA_UL_CH2"]

MIC_CODEC = [("Mic Type Mux", "ACC"), ("PGA L Mux", "AIN0"), ("PGA R Mux", "AIN0"),
             ("ADC L Mux", "Left Preamplifier"), ("ADC R Mux", "Right Preamplifier"),
             ("PGA Volume", "4,4"), ("Built-in Mic Switch", "on")]
def mailbox(msg_id, p16=0, p32=0):
    """16 bytes: data[0] 0xFFFFFFFF, data[1] id<<16 | p16, channel, seq, reserved = p32"""
    return struct.pack("<IIHHI", 0xFFFFFFFF, (msg_id << 16) | (p16 & 0xFFFF), CH_TX, 0, p32)


def payload(msg_id, data_type, data):
    """16 + 6 + N bytes: data[0] 0, data[1] N+6, channel, seq, reserved id<<16 | N+6,
    then u16 0xA2A2, u16 type, u16 N, data"""
    n = len(data)
    if n > 3434:
        raise ValueError("speech payload too long")
    return (struct.pack("<IIHHI", 0, n + 6, CH_TX, 0, (msg_id << 16) | (n + 6))
            + struct.pack("<HHH", 0xA2A2, data_type, n) + bytes(data))


def sph_info(application=APP_NORMAL):
    """sph_info_t, 128 bytes; no speech parameters (param path 0, valid 0)"""
    b = bytearray(128)
    b[0] = application
    b[2] = RATE_ENUM
    return b


def parse(pkt):
    """-> (msg_id, p16, p32, kind) for a packet read from /dev/ccci_aud"""
    if len(pkt) < 16:
        return None
    d0, d1, ch, seq, res = struct.unpack_from("<IIHHI", pkt)
    if d0 == 0xFFFFFFFF:
        return d1 >> 16, d1 & 0xFFFF, res, "mailbox"
    return res >> 16, res & 0xFFFF, len(pkt) - 16, "payload"


HANDSET = [('Speaker Switch','off'),('RCV Mux','Voice Playback'),
           ('Handset Volume','9'),('Earpiece Switch','on')]
SETTINGS = HANDSET + MIC_CODEC + [(name,'on') for name in ROUTES]


def amixer(op,name,*args):
    return subprocess.check_output(['amixer','-c','cosmo',op,'name='+name,*args],
                                   timeout=2,text=True)


def snapshot():
    values={}
    for name,_ in SETTINGS:
        raw=amixer('cget',name)
        values[name]=re.search(r': values=([^\n]+)',raw)[1]
    return values


def pulse(uid,*args):
    return subprocess.check_output(['runuser','-u',pwd.getpwuid(uid).pw_name,'--',
        'env','XDG_RUNTIME_DIR=/run/user/'+str(uid),'pactl',*args],timeout=3,text=True)


def restore(directory,uid):
    marker=directory/'voice.json'
    if not marker.exists():
        return
    state=json.loads(marker.read_text())
    errors=[]
    for name,value in reversed(list(state['values'].items())):
        try:
            amixer('cset',name,value)
        except Exception as exc:
            errors.append(exc)
    for sink in state['sinks']:
        try:
            pulse(uid,'suspend-sink',sink,'0')
        except Exception as exc:
            errors.append(exc)
    if errors:
        raise RuntimeError('audio restore incomplete') from errors[0]
    marker.unlink()


class Route:
    def __init__(self,directory,uid):
        self.directory,self.uid=directory,uid
        self.lines=None
        self.handles=[]
        self.lib=ctypes.CDLL('libasound.so.2')

    def pcm(self,stream):
        lib=self.lib
        def check(rc):
            if rc<0:
                raise OSError(-rc,'speech PCM')
        h=ctypes.c_void_p()
        check(lib.snd_pcm_open(ctypes.byref(h),PCM_NAME.encode(),stream,1))
        self.handles.append(h)
        # Signed 16-bit interleaved stereo. Hostless DAI transfers no buffers.
        check(lib.snd_pcm_set_params(h,2,3,2,RATE,0,100000))
        sw=ctypes.c_void_p()
        boundary=ctypes.c_ulong()
        check(lib.snd_pcm_sw_params_malloc(ctypes.byref(sw)))
        try:
            check(lib.snd_pcm_sw_params_current(h,sw))
            check(lib.snd_pcm_sw_params_get_boundary(sw,ctypes.byref(boundary)))
            check(lib.snd_pcm_sw_params_set_stop_threshold(h,sw,boundary))
            check(lib.snd_pcm_sw_params_set_start_threshold(h,sw,boundary))
            check(lib.snd_pcm_sw_params_set_silence_threshold(h,sw,ctypes.c_ulong(0)))
            check(lib.snd_pcm_sw_params_set_silence_size(h,sw,boundary))
            check(lib.snd_pcm_sw_params(h,sw))
        finally:
            lib.snd_pcm_sw_params_free(sw)
        check(lib.snd_pcm_start(h))

    def start(self):
        import gpiod
        from gpiod.line import Direction,Value
        self.low=Value.INACTIVE
        sinks=[row.split()[1] for row in pulse(self.uid,'list','short','sinks').splitlines()
               if row.split()[1].startswith('alsa_output.platform-sound.')]
        marker=self.directory/'voice.json'
        tmp=marker.with_suffix('.tmp')
        tmp.touch(mode=0o600)
        tmp.write_text(json.dumps(dict(values=snapshot(),sinks=sinks)))
        tmp.replace(marker)
        for sink in sinks:
            pulse(self.uid,'suspend-sink',sink,'1')
        for _ in range(20):
            if all(p.read_text().strip()=='closed' for p in Path('/proc/asound/cosmo').glob('pcm*/sub*/status')):
                break
            time.sleep(.05)
        else:
            raise RuntimeError('codec busy')
        for name,value in SETTINGS:
            amixer('cset',name,value)
        self.lines=gpiod.request_lines('/dev/gpiochip0',consumer='cosmarchy-handset',
            config={(107,108):gpiod.LineSettings(direction=Direction.OUTPUT,output_value=Value.ACTIVE)})
        self.pcm(0)
        self.pcm(1)

    def stop(self):
        try:
            for h in self.handles:
                self.lib.snd_pcm_drop(h)
                self.lib.snd_pcm_close(h)
            self.handles.clear()
            if self.lines:
                try:
                    self.lines.set_values({108:self.low,107:self.low})
                finally:
                    self.lines.release()
                    self.lines=None
        finally:
            restore(self.directory,self.uid)


class Voice:
    def __init__(self,directory,uid):
        self.route=Route(directory,uid)
        self.fd=None
        self.active=False
        self.last_em=0

    def send(self,packet):
        if os.write(self.fd,packet)!=len(packet):
            raise OSError('short speech write')

    def pump(self,want=None):
        deadline=time.monotonic()+3
        for _ in range(256):
            left=deadline-time.monotonic()
            if left<=0 or not select.select([self.fd],[],[],left if want else 0)[0]:
                break
            msg=parse(os.read(self.fd,4096))
            if not msg:
                raise OSError('invalid speech packet')
            mid=msg[0]
            if mid==want:
                return
            if mid in ACKS:
                if mid==0xAF70:
                    if time.monotonic()-self.last_em<10:
                        continue
                    self.last_em=time.monotonic()
                self.send(mailbox(ACKS[mid]))
        if want:
            raise TimeoutError('speech acknowledgement missing')

    def __enter__(self):
        self.fd=os.open(DEV,os.O_RDWR|os.O_NONBLOCK)
        return self

    def set_active(self,enable):
        if enable==self.active:
            return
        if enable:
            try:
                self.route.start()
                self.pump()
                self.active=True
                self.send(payload(SPH_ON,SPH_INFO_TYPE,sph_info()))
                self.pump(0xAF20)
                print('Handset speech ON acknowledged',flush=True)
            except Exception:
                if self.active:
                    self.set_active(False)
                else:
                    self.route.stop()
                raise
        else:
            self.active=False
            try:
                self.send(mailbox(SPH_OFF))
                self.pump(0xAF21)
                print('Handset speech OFF acknowledged',flush=True)
            finally:
                self.route.stop()

    def __exit__(self,*args):
        try:
            self.set_active(False)
        finally:
            os.close(self.fd)
