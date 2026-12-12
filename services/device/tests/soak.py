#!/usr/bin/python3 -I
"""Read-only two-hour idle observation. Never emit network or subscriber identifiers."""
import json
from pathlib import Path
import subprocess
import time


def output(*args):
    return subprocess.check_output(args,text=True,timeout=6,stderr=subprocess.DEVNULL).strip()


def sample():
    cover=dict(item.split('=',1) for item in output('/usr/local/bin/cosmarchy-cover','status').split() if '=' in item)
    requested=cover.get('requested')
    on=requested=='on'
    active=output('systemctl','is-active','cosmo-cover')=='active'
    stats=Path('/sys/power/suspend_stats')
    return dict(awake=on, link=(cover.get('link')=='responsive') if on else None,
                calls=cover.get('callerid')=='1' if on else None,
                service=active, restarts=int(output('systemctl','show','-p','NRestarts','--value','cosmo-cover')),
                modem_idle=not Path('/dev/wwan0at0').exists(), speech_closed=not Path('/dev/ccci_aud').exists(),
                phone_audio_closed=all((Path('/proc/asound/cosmo')/device/'sub0/status').read_text().strip()=='closed'
                                       for device in ('pcm7p','pcm7c')),
                suspended=int((stats/'success').read_text()), failed_suspends=int((stats/'fail').read_text()),
                free_mb=int(Path('/proc/meminfo').read_text().split('MemAvailable:')[1].split()[0])//1024)


if __name__=='__main__':
    start=time.monotonic()
    for i in range(61):
        time.sleep(max(0,start+i*120-time.monotonic()))
        try:
            result=sample()
        except Exception as exc:
            result=dict(error=type(exc).__name__)
        print(json.dumps(dict(sample=i,seconds=round(time.monotonic()-start),**result)),flush=True)
