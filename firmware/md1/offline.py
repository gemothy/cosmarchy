#!/usr/bin/python3 -I
"""Offline MT6771 diagnostic. No SIM identifiers are printed or retained."""
import fcntl, os, re, runpy, signal, subprocess, sys, time
from pathlib import Path
from types import SimpleNamespace

BASE = Path(__file__).resolve().parent
m = SimpleNamespace(**runpy.run_path(str(BASE/'cosmo-lte')))
g = m.modem_boot.__globals__
g['KO'] = str(BASE/'cosmo-md1.ko')
g['FSD'] = str(BASE/'ccci-fsd')
m.cfg.update(MODE='mm',VOICE='no',MODULE_ARGS='crystal_32k=0 cldma_dma_bits=32 trace=0 log_traffic=0')
# Record termination synchronously, unwind only between operations. In
# particular, never interrupt a kernel stage, UART write or SIM switch.
stopping = False

def request_stop(signum, frame):
    global stopping
    stopping = True

def checkpoint():
    if stopping:
        raise InterruptedError('offline inventory cancelled')

def check(test, msg):
    if not test:
        raise RuntimeError(msg)
def switch(setting):
    subprocess.run(['/usr/bin/python3','-I',BASE/'aw6302.py',setting],
                   check=True,stdout=subprocess.DEVNULL)
def query(at, command, timeout=12):
    result, lines = at.cmd(command,timeout,quiet=True)
    check(result=='OK','command failed: '+command)
    return lines
def euicc(at):
    read_lpac=runpy.run_path(str(BASE/'transport.py'))['read_lpac']
    for cmd in (('chip','info'),('profile','list')):
        checkpoint()
        response=read_lpac(BASE/'lpac',at,cmd)
        check(response['code']==0,'chip operation failed')
        info=response['data']
        if cmd[0]=='chip':
            check(isinstance(info,dict) and re.fullmatch('[0-9]{32}',str(info.get('eidValue',''))),'missing EID')
            print('eUICC returned a valid-length EID (redacted)',flush=True)
        else:
            check(isinstance(info,list),'unexpected profile list')
            print('Stored eSIM profiles:',len(info),flush=True)
            for kind in ('test', 'operational', 'provisioning'):
                count = sum(profile.get('profileClass') == kind for profile in info)
                print(kind.capitalize() + ' profiles:', count, flush=True)
            for state in ('enabled', 'disabled'):
                print(state.capitalize()+':',sum(str(profile.get('profileState')).lower()==state for profile in info),flush=True)
def cold_start():
    # LK stores its table inside memory consumed by the first modem boot.
    # Save only a driver-validated live table. /run is cleared every boot.
    cache=Path('/run/cosmarchy-md1')
    cache.mkdir(mode=0o700,exist_ok=True)
    check(cache.stat().st_uid==0 and cache.stat().st_mode & 0o077==0,'cache permissions')
    tags=cache/'lk-tags.bin'
    fw=Path('/usr/lib/firmware/cosmo-md1-lk-tags.bin')
    if fw.is_symlink() and fw.readlink()==tags:
        fw.unlink()  # stale link left by an interrupted test
    check(not os.path.lexists(fw),'firmware name already occupied')
    def guarded_run(word):
        if word!='off':
            checkpoint()
        if word=='1a':
            status=Path(m.DBG,'status').read_text()
            check('LK tags ok' in status and 'smem ok' in status,'no valid LK table')
            if 'source: live block' in status:
                data=Path(m.DBG,'lk_tags_live').read_bytes()
                check(0<len(data)<=65536,'invalid live LK size')
                tmp=cache/'new'
                tmp.write_bytes(data)
                tmp.chmod(0o600)
                tmp.replace(tags)
                print('Validated live LK table cached for this boot',flush=True)
            else:
                check(tags.is_file() and 'source: firmware file' in status,'unknown LK source')
                print('Validated this boot’s cached LK table',flush=True)
        m.run(word)
    # m.run remains the original function. modem_boot looks up run in its globals.
    g['run']=guarded_run
    linked=False
    try:
        if tags.exists():
            fw.symlink_to(tags)
            linked=True
        m.modem_boot(network=False)
    finally:
        g['run']=m.run
        if linked and fw.is_symlink() and fw.readlink()==tags:
            fw.unlink()
def check_at_only():
    # The net stage normally checks HS2 before registering ccmni0. Since
    # inventory skips that stage, check the handshake explicitly here.
    check('HS2 seen' in Path(m.DBG,'status').read_text(),'incomplete modem handshake')
    for flag in ('allow_net','cldma_early'):
        check(Path(m.PARAMS,flag).read_text().strip()=='N','unexpected data path setting')
    check(not any(Path('/sys/class/net').glob('ccmni*')),'cellular interface present')

def idle_or_unloaded():
    # stage() also returns None if debugfs is unavailable or malformed.
    stage=m.stage()
    return stage=='idle' or (stage is None and not Path('/sys/module/cosmo_md1').exists())

def main():
    check(os.getuid()==0 and sys.argv[1:] in (['sim'],['esim']),'use sim or esim as root')
    guarded(lambda before: inspect_cards(sys.argv[1]=='esim',before))

def guarded(operation):
    check(os.getuid()==0,'root required')
    check(os.uname().release=='6.18.58-cosmo','unexpected kernel')
    check(Path('/sys/firmware/devicetree/base/modem@10014000/compatible').read_bytes()==b'cosmo,mt6771-md1-draft\0','unexpected modem')
    check(subprocess.check_output(['findmnt','-n','-o','FSTYPE','/run']).strip()==b'tmpfs','/run must be volatile')
    lock=open('/run/cosmarchy-sim.lock','a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    check(not Path('/run/cosmarchy-private').exists(),'privacy mode')
    check(idle_or_unloaded(),'modem busy or unreadable')
    for service in ['ModemManager','cosmo-lte',m.FSUNIT]:
        check(subprocess.run(['systemctl','is-active','--quiet',service]).returncode in (3,4),'service active')
    check(not Path(m.WWAN_AT).exists(),'AT port busy')
    m.nv_guard()
    before=m.nv_sums()
    check(all(re.fullmatch('[0-9a-f]{64}',h) for h in before.values()) and len(before)==6,'missing checksum')
    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(sig, request_stop)
    checkpoint()
    operation(before)
    checkpoint()

def inspect_cards(esim, before, on_ready=None):
    at=None
    try:
        if esim:
            switch('card2')
        checkpoint()
        cold_start()
        check(subprocess.run(['systemctl','is-active','--quiet',m.FSUNIT]).returncode==0,'file service failed')
        check(not m.modem_trouble(),'modem reported an exception')
        check_at_only()
        print('MD1 handshake, filesystem and WWAN AT ready. Cellular data interface disabled.',flush=True)
        at=m.AT(m.WWAN_AT)
        query(at,'ATE0')
        query(at,'AT+CFUN=4',30)
        check(any(re.match(r'^\+CFUN:\s*4\b',line) for line in query(at,'AT+CFUN?')),'flight mode not confirmed')
        print('Radio offline',flush=True)
        checkpoint()
        time.sleep(4)
        checkpoint()
        if esim:
            query(at,'AT+ESUO=5')
            try:
                at.cmd('AT+CCHC=1',quiet=True)
                query(at,'AT+ESIMS?')
                (on_ready if on_ready is not None else euicc)(at)
            finally:
                query(at,'AT+ESUO=4')
        else:
            for _ in range(8):
                checkpoint()
                final,lines=at.cmd('AT+CPIN?',quiet=True)
                state=next((x.split(':',1)[1].strip() for x in lines if x.startswith('+CPIN:')),None)
                if final=='OK' and state in ('READY','SIM PIN','SIM PUK'):
                    print('SIM status:',state,flush=True)
                    if on_ready is not None:
                        check(state=='READY','physical SIM locked')
                        checkpoint()
                        on_ready(at)
                    break
                time.sleep(2)
            else:
                raise RuntimeError('no SIM-ready response')
    finally:
        try:
            if at is not None:
                at.close()
        finally:
            try:
                m.modem_off()
                check(idle_or_unloaded(),'unexpected shutdown state')
                if esim:
                    switch('off')
            finally:
                check(m.nv_sums()==before,'calibration changed')
                print('Six partition checksums unchanged. End stage:',m.stage(),flush=True)
if __name__=='__main__':
    try:
        main()
    except InterruptedError:
        sys.exit('Offline inventory cancelled')
