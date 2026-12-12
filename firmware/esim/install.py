#!/usr/bin/python3 -I
"""Install a reviewed eSIM. No profile selection, deletion or cellular attachment."""
import contextlib
import ipaddress
import json
import os
from pathlib import Path
import resource
import runpy
import socket
import ssl
import sys

BASE=Path(__file__).resolve().parent
request=runpy.run_path(str(BASE/'activation.py'))['request']


def public_server(host):
    # Resolve once, verify TLS before switching the SIM and pin the address in curl.
    for info in socket.getaddrinfo(host,443,socket.AF_INET,socket.SOCK_STREAM):
        address=info[4][0]
        ip=ipaddress.ip_address(address)
        if not ip.is_global or ip.is_multicast or ip.is_reserved:
            continue
        try:
            with socket.create_connection((address,443),timeout=8) as sock:
                with ssl.create_default_context().wrap_socket(sock,server_hostname=host):
                    return host,address
        except OSError:
            continue
    raise ConnectionError('server')


def inventory(exchange,at):
    result=exchange(BASE/'lpac-private',at,('profile','list'))
    if result['code']!=0 or not isinstance(result['data'],list):
        raise RuntimeError('inventory')
    states={p['iccid']:(p['profileClass'],p['profileState']) for p in result['data']}
    if len(states)!=len(result['data']) or not all(states):
        raise RuntimeError('invalid profile list')
    return states


def provision(at,exchange,server,secret):
    before=inventory(exchange,at)
    result=exchange(BASE/'lpac-private',at,('install-stdin',),server=server,secret=secret)
    if result['code']!=0:
        raise RuntimeError('download')
    after=inventory(exchange,at)
    added=after.keys()-before.keys()
    if len(added)!=1 or any(after.get(k)!=v for k,v in before.items()):
        return 'check'
    kind,state=after[added.pop()]
    if kind.lower()!='operational' or state.lower()!='disabled':
        return 'check'
    # Acknowledge this installation only. Never flush unrelated pending notifications.
    try:
        seq=result['data']['seqNumber']
        if type(seq)!=int or not 0<=seq<=0xffffffff:
            return 'pending'
        reply=exchange(BASE/'lpac-private',at,('notification','process',str(seq)),server=server)
        return 'installed' if reply['code']==0 else 'pending'
    except Exception:
        return 'pending'


def install(raw):
    try:
        host,secret=request(raw)
    except ValueError:
        return 'invalid'
    try:
        server=public_server(host)
    except OSError:
        return 'network'
    hw=runpy.run_path(str(BASE/'offline.py'))
    exchange=runpy.run_path(str(BASE/'transport.py'))['_exchange']
    result='busy'
    def ready(at):
        nonlocal result
        result='check'
        result=provision(at,exchange,server,secret)
    def guarded(before):
        nonlocal result
        result='hardware'
        hw['inspect_cards'](True,before,ready)
    try:
        hw['guarded'](guarded)
    except Exception:
        return result if result in ('busy','hardware') else 'check'
    return result


if __name__=='__main__':
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    if os.getuid()!=0 or len(sys.argv)!=1:
        sys.exit(2)
    result='invalid'
    try:
        with open(os.devnull,'w') as sink, contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
            result=install(json.loads(sys.stdin.buffer.read(2049)))
    except Exception:
        result='check'
    print(result)
