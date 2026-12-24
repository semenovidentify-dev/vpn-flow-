#!/usr/bin/env python3
"""Install the audited 0.17 stats candidate for KTalk only; fail closed.

The supplying command must pin the exact candidate SHA-256 from the successful
candidate CI run. The installed stock 338 wrapper must match its audited blob.
No raw keys, room URLs, configs or command lines are printed or copied out.
"""
import argparse
import contextlib
import fcntl
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import signal
import stat
import struct
import subprocess
import sys
import tempfile
import time
import urllib.request

HOME=Path('/opt/obhodus-reserve338')
STATE=Path('/var/lib/obhodus-manager')
MTS_CONFIG=Path('/etc/ghostlane-rtc/mts.yaml')
UNITS=Path('/etc/systemd/system')
BACKUP_ROOT=Path('/root')
MAIN='ghostlane-mts.service'
KTALK='obhodus-reserve-ktalk.service'
DION='obhodus-reserve-dion.service'
STOCK={'x86_64':'1b2010ba55de5c6b8a858e0d19cc3ba47f24c6e15f86a58a49a810b832a97cbe',
       'aarch64':'26733591b7712834c7725a3b61b970baf0a157dac67ba396394b88b67a64604c'}
WRAPPER_BLOB='af3cc61d14edc3997588a965d281a319462711f9'
KEY_ID=re.compile(r'[a-f0-9]{16}\Z')
DIGEST=re.compile(r'[a-f0-9]{64}\Z')
MAX_BINARY=100*1024**2

class Stop(Exception): pass
def require(condition,message):
    if not condition: raise Stop(message)
def sha(raw): return hashlib.sha256(raw).hexdigest()
def git_blob(raw): return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
def safe_dir(path):
    s=path.lstat()
    require(stat.S_ISDIR(s.st_mode) and s.st_uid==0 and not s.st_mode&0o022,'Unexpected directory')
def private(path,limit=MAX_BINARY,root=True):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd,'rb') as f:
        s=os.fstat(f.fileno())
        require(stat.S_ISREG(s.st_mode) and (not root or (s.st_uid==0 and not s.st_mode&0o022)),'Unexpected file')
        require(s.st_size<=limit,'Unexpected file size')
        raw=f.read(limit+1)
        require(len(raw)<=limit,'Unexpected file size')
        return raw

def atom(path, raw, mode):
    fd,tmp=tempfile.mkstemp(prefix='.ktalk-stats-',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as f:
            os.fchmod(f.fileno(),mode)
            f.write(raw); f.flush(); os.fsync(f.fileno())
        os.replace(tmp,path)
        d=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
        try: os.fsync(d)
        finally: os.close(d)
    finally:
        Path(tmp).unlink(missing_ok=True)

@contextlib.contextmanager
def lock(path):
    fd=os.open(path,os.O_CREAT|os.O_WRONLY|os.O_NOFOLLOW,0o600)
    try:
        st=os.fstat(fd)
        require(stat.S_ISREG(st.st_mode) and st.st_uid==0 and not st.st_mode&0o022,'Unexpected lock')
        try: fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError: raise Stop('Manager/reserve is busy; no change')
        yield
    finally: os.close(fd)

def ctl(*args,check=True):
    return subprocess.run(['systemctl',*args],check=check,timeout=40,capture_output=True,text=True)
def active(unit): return ctl('is-active','--quiet',unit,check=False).returncode==0
def identity(unit):
    if not active(unit): return None
    data=ctl('show',unit,'-p','InvocationID','--value').stdout.strip()
    require(re.fullmatch('[a-f0-9]{32}',data) and data!='0'*32,'Missing service invocation')
    return data

def verify_elf(raw):
    arch=platform.machine()
    require(arch in STOCK,'Unsupported architecture')
    require(len(raw)>=64 and raw[:6]==b'\x7fELF\x02\x01' and struct.unpack_from('<H',raw,18)[0]==({'x86_64':62,'aarch64':183}[arch]),'Wrong ELF architecture')

def patch_wrapper(raw,candidate_digest):
    require(git_blob(raw)==WRAPPER_BLOB,'Installed reserve wrapper differs; no change')
    require(DIGEST.fullmatch(candidate_digest),'Invalid candidate digest')
    s=raw.decode()
    def one(old,new):
        nonlocal s
        require(s.count(old)==1,'Unexpected wrapper anchor')
        s=s.replace(old,new,1)
    one("BINARY = HOME / 'olcrtc'","BINARY = HOME / 'olcrtc'\nKTALK_BINARY = HOME / 'olcrtc-ktalk-stats'\nKTALK_HASH = '"+candidate_digest+"'")
    one('def launch(raw, uid, gid):','def launch(raw, uid, gid, path):')
    one('subprocess.Popen([str(BINARY),','subprocess.Popen([str(path),')
    one('def monitor(p, identity):','def monitor(p, identity, path):')
    one('child = launch(content, identity.pw_uid, identity.pw_gid)','child = launch(content, identity.pw_uid, identity.pw_gid, path)')
    one('    verified(private(BINARY))\n    while True:\n        monitor(p, who)',
        "    verified(private(BINARY))\n    path = BINARY\n    if p == 'ktalk':\n        require(digest(private(KTALK_BINARY)) == KTALK_HASH, 'KTalk stats core integrity failed.')\n        path = KTALK_BINARY\n    while True:\n        monitor(p, who, path)")
    compile(s,'reserve.py','exec')
    return s.encode()

def ring_ids(raw):
    lines=raw.decode().splitlines()
    require(len(lines)>=3 and lines[0]=='# obhodus-manager/v2' and lines[1].startswith('# '),'Unexpected shared key ring')
    keys=lines[2:]
    require(1<=len(keys)<=100 and len(set(keys))==len(keys) and all(DIGEST.fullmatch(k) for k in keys),'Unexpected shared key ring')
    users=json.loads(lines[1][2:])['users']
    require(keys==[u['key'] for u in users if u['active'] is True],'Shared key ring mismatch')
    return sorted(sha(bytes.fromhex(k))[:16] for k in keys)

def read_stats():
    try:
        o=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with o.open('http://127.0.0.1:19465/stats',timeout=2) as r:
            raw=r.read(262145)
        if len(raw)>262144: return None
        d=json.loads(raw)
        return d if isinstance(d,dict) else None
    except (OSError,ValueError,TypeError): return None

def valid_stats(d,expected):
    if not d or d.get('link')!='up': return False
    if expected is None: return True
    sessions=d.get('sessions')
    return (d.get('ring_key_ids')==expected and isinstance(sessions,dict) and
            all(k in expected and KEY_ID.fullmatch(k) and type(n) is int and 1<=n<=128 for k,n in sessions.items()))

def health(expected,timeout=105):
    deadline=time.monotonic()+timeout
    good=0
    while time.monotonic()<deadline:
        good=good+1 if active(KTALK) and valid_stats(read_stats(),expected) else 0
        if good>=5: return True
        time.sleep(2)
    return False

def run(candidate,expected_digest):
    require(os.geteuid()==0,'Run as root')
    require(DIGEST.fullmatch(expected_digest),'Invalid candidate digest')
    raw=private(candidate,root=False)
    require(sha(raw)==expected_digest,'Candidate SHA-256 mismatch; no change')
    verify_elf(raw)
    for p in (HOME,STATE,UNITS,BACKUP_ROOT): safe_dir(p)
    wrapper=HOME/'reserve.py'
    core=HOME/'olcrtc'
    target=HOME/'olcrtc-ktalk-stats'
    with lock(STATE/'core-operation.lock'), lock(HOME/'install.lock'):
        require(not (STATE/'core-trial.json').exists(),'Main core trial pending; no change')
        require(not target.exists() and not target.is_symlink(),'Stats candidate already exists; no change')
        old=private(wrapper,limit=262144)
        new=patch_wrapper(old,expected_digest)
        require(sha(private(core))==STOCK[platform.machine()],'Stock reserve core mismatch; no change')
        # Compare installed unit with the audited wrapper's own deterministic
        # unit content; evaluating only the already verified file is safe.
        scope={'__name__':'reserve_verify'}
        exec(compile(old,'reserve.py','exec'),scope)
        require(private(UNITS/(KTALK))==scope['unit']('ktalk'),'KTalk service differs; no change')
        paths=(STATE/'keys.txt',HOME/'ktalk.room',MTS_CONFIG,core)
        # Read locally for integrity checks only, do not print or store copies.
        before={p:sha(private(p)) for p in paths}
        expected=ring_ids(private(STATE/'keys.txt',limit=262144))
        main_before,dion_before=identity(MAIN),identity(DION)
        require(main_before is not None and identity(KTALK) is not None and valid_stats(read_stats(),None),
                'Existing MTS/KTalk not healthy; no change')
        backup=Path(tempfile.mkdtemp(prefix='obhodus-ktalk-stats-backup.',dir=BACKUP_ROOT))
        atom(backup/'reserve.py',old,0o600)
        # Stage an independent executable before changing the wrapper.
        # DION continues to select stock /opt/obhodus-reserve338/olcrtc.
        stopping=False
        wrote_source=False
        try:
            atom(target,raw,0o755)
            atom(wrapper,new,0o600); wrote_source=True
            stopping=True
            ctl('restart',KTALK)
            require(health(expected),'KTalk stats/ring health check failed')
            require(identity(MAIN)==main_before and identity(DION)==dion_before,'Other service changed; rollback')
            require({p:sha(private(p)) for p in paths}==before,'Shared config changed; rollback')
        except BaseException:
            print('KTalk update failed; restoring previous wrapper',file=sys.stderr)
            # If no restart was attempted, the existing service still uses
            # the old code in memory. Do not disturb it.
            if stopping: ctl('stop',KTALK,check=False)
            try:
                if wrote_source or wrapper.read_bytes()!=old: atom(wrapper,old,0o600)
                target.unlink(missing_ok=True)
                if stopping:
                    ctl('reset-failed',KTALK,check=False)
                    ctl('start',KTALK)
                    require(health(None),'Rollback started but room not healthy; preserve backup')
            except BaseException:
                print('KTalk rollback needs manual inspection; backup: '+str(backup),file=sys.stderr)
                raise
            print('Rollback restored stock KTalk; backup: '+str(backup),file=sys.stderr)
            raise
        print('KTALK STATS READY; active ring verified; backup: '+str(backup))
        print('MTS, DION, stock binary, keys and room configuration unchanged.')

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--candidate',type=Path,required=True)
    parser.add_argument('--sha256',required=True)
    args=parser.parse_args()
    os.umask(0o077)
    def interrupted(*_): raise KeyboardInterrupt
    for sig in (signal.SIGTERM,signal.SIGHUP): signal.signal(sig,interrupted)
    try: run(args.candidate,args.sha256)
    except Stop as e: raise SystemExit(str(e))
    except BaseException as e: raise SystemExit('Deployment stopped ('+type(e).__name__+'); no raw details printed')
if __name__=='__main__': main()
