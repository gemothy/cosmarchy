"""Replay the installed cosmo-cover format from current Linux state, no UART."""
import datetime, struct, subprocess
from pathlib import Path
root=Path('/sys/class/power_supply/battery')
t=datetime.datetime.now()
def packet(cmd,payload):
    return struct.pack('>4sIII', b'X!X!',16+len(payload),cmd,1)+payload
clock=packet(8,struct.pack('>7I',t.day,t.month-1,t.year,t.hour,t.minute,t.second,0))
battery=packet(42,struct.pack('>H',int((root/'capacity').read_text())))
charging=int((root/'status').read_text().strip()=='Charging')
subprocess.run(['./live',str(charging)],input=clock+battery,check=True)
