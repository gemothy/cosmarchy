#!/usr/bin/env python3
"""Validate a two-hour, plugged-in, open-lid, idle phone test from JSON lines."""
import json
import sys


def summarize(rows):
    if len(rows)!=61:
        raise ValueError('expected 61 samples')
    memory=[]
    gaps=[]
    for i,row in enumerate(rows):
        if not isinstance(row,dict) or 'error' in row:
            raise ValueError(f'sample {i} unavailable')
        for field in ('sample','seconds','free_mb','restarts','suspended','failed_suspends'):
            if type(row.get(field)) is not int or row[field]<0:
                raise ValueError(f'sample {i} invalid {field}')
        if row['sample']!=i or abs(row['seconds']-120*i)>10:
            raise ValueError(f'sample {i} invalid sequence or timing')
        if i:
            gaps.append(row['seconds']-rows[i-1]['seconds'])
        for field in ('awake','link','calls','service','modem_idle','speech_closed','phone_audio_closed'):
            if row.get(field) is not True:
                raise ValueError(f'sample {i} failed {field}')
        for field in ('restarts','suspended','failed_suspends'):
            if row[field]!=rows[0][field]:
                raise ValueError(f'sample {i} changed {field}')
        memory.append(row['free_mb'])
    return dict(samples=len(rows),duration_s=sum(gaps),max_interval_s=max(gaps),
                min_available_mib=min(memory),max_available_mib=max(memory),
                start_available_mib=memory[0],end_available_mib=memory[-1],
                new_restarts=0,new_failed_suspends=0)


if __name__=='__main__':
    try:
        print(json.dumps(summarize([json.loads(line) for line in sys.stdin]),indent=2))
    except (ValueError,TypeError) as exc:
        sys.exit(f'Incomplete or unhealthy test: {exc}')
