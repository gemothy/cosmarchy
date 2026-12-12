"""Strict subset of SGP.22 supported by the pinned lpac helper. No network I/O."""
import re


def parse(code, pin=''):
    if not isinstance(code,str) or not isinstance(pin,str) or len(code)>550:
        raise ValueError('format')
    parts=code.strip(' ').split('$')
    if not 3<=len(parts)<=5 or parts[0] not in ('LPA:1','1'):
        raise ValueError('format')
    host=parts[1].lower()
    labels=host.split('.')
    if (not parts[1].isascii() or len(host)>253 or len(labels)<2 or
        not re.fullmatch('[a-z]{2,63}',labels[-1]) or
        any(not re.fullmatch('[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?',s) for s in labels)):
        raise ValueError('server')
    if not re.fullmatch('[a-zA-Z0-9-]{1,255}',parts[2]):
        raise ValueError('matching')
    # lpac 2.3.0 silently ignores an SM-DP+ OID. Never drop that constraint.
    if len(parts)>3 and parts[3]:
        raise ValueError('oid')
    if len(parts)==5 and parts[4] not in ('0','1'):
        raise ValueError('flag')
    if pin and not re.fullmatch('[0-9]{1,32}',pin):
        raise ValueError('pin')
    if len(parts)==5 and parts[4]=='1' and not pin:
        raise ValueError('required')
    parts[:2]=['LPA:1',host]
    return host,'$'.join(parts)


def request(raw):
    if not isinstance(raw,dict) or set(raw)!={'action','host','code','pin'}:
        raise ValueError('request')
    host,code=parse(raw['code'],raw['pin'])
    if raw['action']!='install-disabled' or raw['host']!=host:
        raise ValueError('review')
    return host,(code+'\n'+raw['pin']+'\n').encode('ascii')
