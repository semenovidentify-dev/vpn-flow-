#!/usr/bin/env python3
"""Install the audited opt-in 0.17 DNS+stats candidate for KTalk only; fail closed.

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
import socket
import secrets
import stat
import struct
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile

HOME=Path('/opt/obhodus-reserve338')
STATE=Path('/var/lib/obhodus-manager')
MTS_CONFIG=Path('/etc/ghostlane-rtc/mts.yaml')
UNITS=Path('/etc/systemd/system')
BACKUP_ROOT=Path('/root')
OPTIN=Path('/etc/obhodus-adguard-optin')
DNS_MARKER='enable-ktalk'
KNOWN_STATS_HASH='dc2e6029b824a1415709dfb019d6e841d6ce3562722f8e586f7c8c3e3409ea46'
KNOWN_STATS_WRAPPER_SHA='de256edf8b10874291952f97ffb3191fceea0c4a521c50d70198b799bc16cb2a'
MAIN='ghostlane-mts.service'
KTALK='obhodus-reserve-ktalk.service'
DION='obhodus-reserve-dion.service'
STOCK={'x86_64':'1b2010ba55de5c6b8a858e0d19cc3ba47f24c6e15f86a58a49a810b832a97cbe',
       'aarch64':'26733591b7712834c7725a3b61b970baf0a157dac67ba396394b88b67a64604c'}
WRAPPER_BLOB='af3cc61d14edc3997588a965d281a319462711f9'
KEY_ID=re.compile(r'[a-f0-9]{16}\Z')
DIGEST=re.compile(r'[a-f0-9]{64}\Z')
MAX_BINARY=100*1024**2
PINNED_DNS_ARCHIVE='f7dd8501ab4b3255210d80569cce187a02387ea187fb4c407c44f31a33bff75c'
PINNED_DNS_BINARY='e2033140919606a46ffc4177f6db319cc979ef1c3051b49be4664ceecc1db1e3'
PINNED_DNS_URL='https://nightly.link/semenovidentify-dev/vpn-flow-/actions/runs/51574153247/isolated-ktalk-egress-dns.zip'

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

def patch_dns_wrapper(raw,candidate_digest):
    if git_blob(raw)==WRAPPER_BLOB:
        new=patch_wrapper(raw,candidate_digest)
        return new.replace(b"olcrtc-ktalk-stats",b"olcrtc-ktalk-dns",1)
    require(sha(raw)==KNOWN_STATS_WRAPPER_SHA,'Installed reserve wrapper is not known stock/stats variant; no change')
    require(sha(private(HOME/'olcrtc-ktalk-stats'))==KNOWN_STATS_HASH,'Existing stats core mismatch; no change')
    require(DIGEST.fullmatch(candidate_digest),'Invalid candidate digest')
    require(raw.count(KNOWN_STATS_HASH.encode())==1 and raw.count(b'olcrtc-ktalk-stats')==1,'Unexpected stats wrapper anchor')
    new=raw.replace(KNOWN_STATS_HASH.encode(),candidate_digest.encode(),1).replace(b'olcrtc-ktalk-stats',b'olcrtc-ktalk-dns',1)
    compile(new,'reserve.py','exec')
    return new

def dns_probe(name):
    qid=secrets.randbelow(65536)
    q=struct.pack('!HHHHHH',qid,0x100,1,0,0,0)+b''.join(bytes([len(x)])+x.encode('ascii') for x in name.split('.'))+b'\x00\x00\x01\x00\x01'
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
        sock.settimeout(4)
        sock.connect(('127.0.0.1',53535));sock.sendall(q);r=sock.recv(65535)
    require(len(r)>=12 and r[:2]==q[:2],'Invalid local DNS response')
    _,flags,qd,an,_,_=struct.unpack('!HHHHHH',r[:12])
    require(flags&0x8000 and qd==1,'Invalid local DNS flags')
    return flags&15,an

def dns_ready():
    try:
        rc,an=dns_probe('example.com')
        return rc==0 and an>0 and dns_probe('doubleclick.net')==(3,0)
    except (OSError,Stop):return False

def install_marker():
    if not OPTIN.exists():
        OPTIN.mkdir(mode=0o755)
        OPTIN.chmod(0o755)
    safe_dir(OPTIN)
    # The unprivileged carrier must be able to read marker at startup.
    require(OPTIN.stat().st_mode&0o005==0o005,'Opt-in directory not readable/traversable')
    marker=OPTIN/DNS_MARKER
    require(not marker.exists() and not marker.is_symlink(),'KTalk DNS marker already exists; no change')
    atom(marker,b'1\n',0o644)
    return marker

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
    target=HOME/'olcrtc-ktalk-dns'
    with lock(STATE/'core-operation.lock'), lock(HOME/'install.lock'):
        require(not (STATE/'core-trial.json').exists(),'Main core trial pending; no change')
        require(not target.exists() and not target.is_symlink(),'DNS candidate already exists; no change')
        require(not (OPTIN/DNS_MARKER).exists() and not (OPTIN/DNS_MARKER).is_symlink(),'KTalk DNS marker already exists; no change')
        require(dns_ready(),'Private AdGuard DNS unavailable; no change')
        old=private(wrapper,limit=262144)
        new=patch_dns_wrapper(old,expected_digest)
        require(sha(private(core))==STOCK[platform.machine()],'Stock reserve core mismatch; no change')
        # Compare installed unit with the audited wrapper's own deterministic
        # unit content; evaluating only the already verified file is safe.
        scope={'__name__':'reserve_verify'}
        exec(compile(old,'reserve.py','exec'),scope)
        require(private(UNITS/(KTALK))==scope['unit']('ktalk'),'KTalk service differs; no change')
        paths=(STATE/'keys.txt',HOME/'ktalk.room',MTS_CONFIG,core)
        if (HOME/'olcrtc-ktalk-stats').exists():paths+=(HOME/'olcrtc-ktalk-stats',)
        # Read locally for integrity checks only, do not print or store copies.
        before={p:sha(private(p)) for p in paths}
        expected=ring_ids(private(STATE/'keys.txt',limit=262144))
        main_before,dion_before=identity(MAIN),identity(DION)
        require(main_before is not None and identity(KTALK) is not None and valid_stats(read_stats(),None),
                'Existing MTS/KTalk not healthy; no change')
        backup=Path(tempfile.mkdtemp(prefix='obhodus-ktalk-dns-backup.',dir=BACKUP_ROOT))
        atom(backup/'reserve.py',old,0o600)
        atom(backup/'candidate.sha256',(expected_digest+'\n').encode(),0o600)
        # Stage an independent executable before changing the wrapper.
        # DION continues to select stock /opt/obhodus-reserve338/olcrtc.
        stopping=False
        wrote_source=False
        marker=None
        try:
            atom(target,raw,0o755)
            atom(wrapper,new,0o600); wrote_source=True
            marker=install_marker()
            stopping=True
            ctl('restart',KTALK)
            require(health(expected),'KTalk stats/ring health check failed')
            require(dns_ready(),'Private AdGuard DNS became unhealthy; rollback')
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
                if marker is not None: marker.unlink(missing_ok=True)
                if stopping:
                    ctl('reset-failed',KTALK,check=False)
                    ctl('start',KTALK)
                    require(health(None),'Rollback started but room not healthy; preserve backup')
            except BaseException:
                print('KTalk rollback needs manual inspection; backup: '+str(backup),file=sys.stderr)
                raise
            print('Rollback restored previous KTalk; backup: '+str(backup),file=sys.stderr)
            raise
        print('KTALK DNS READY; active ring verified; backup: '+str(backup))
        print('MTS, DION, stock/stats binaries, keys and room configuration unchanged. Test actual client connection before updating MTS.')

def rollback(backup):
    require(os.geteuid()==0,'Run as root')
    require(backup.parent==BACKUP_ROOT and backup.name.startswith('obhodus-ktalk-dns-backup.'),'Unrecognized backup path')
    safe_dir(backup)
    for p in (HOME,STATE,UNITS,BACKUP_ROOT,OPTIN):safe_dir(p)
    digest=private(backup/'candidate.sha256',limit=128).decode().strip()
    require(DIGEST.fullmatch(digest),'Invalid candidate digest')
    old=private(backup/'reserve.py',limit=262144)
    new=patch_dns_wrapper(old,digest)
    wrapper=HOME/'reserve.py';target=HOME/'olcrtc-ktalk-dns';marker=OPTIN/DNS_MARKER
    with lock(STATE/'core-operation.lock'), lock(HOME/'install.lock'):
        require(not (STATE/'core-trial.json').exists(),'Main core trial pending; no change')
        require(private(wrapper,limit=262144)==new and sha(private(target))==digest and private(marker,limit=8)==b'1\n','Current installation differs; no change')
        paths=(STATE/'keys.txt',HOME/'ktalk.room',MTS_CONFIG,HOME/'olcrtc')
        before={p:sha(private(p)) for p in paths}
        main_before,dion_before=identity(MAIN),identity(DION)
        ctl('stop',KTALK)
        atom(wrapper,old,0o600);marker.unlink();target.unlink()
        ctl('reset-failed',KTALK,check=False);ctl('start',KTALK)
        require(health(None),'Previous KTalk not healthy; preserve backup')
        require(identity(MAIN)==main_before and identity(DION)==dion_before,'Other service changed')
        require({p:sha(private(p)) for p in paths}==before,'Shared config changed')
        print('KTALK DNS ROLLED BACK; previous core restored, keys unchanged.')

def pinned_candidate(install=False):
    require(platform.machine()=='x86_64','Only tested AMD64 candidate available')
    with tempfile.TemporaryDirectory(prefix='obhodus-ktalk-dns-') as td:
        folder=Path(td);archive=folder/'candidate.zip'
        subprocess.run(['curl','-4','--fail','--silent','--show-error','--location',
            '--proto','=https','--proto-redir','=https','--max-redirs','5',
            '--retry','2','--retry-all-errors','--retry-max-time','120',
            '--connect-timeout','10','--max-time','90',
            '--max-filesize',str(MAX_BINARY),'-o',str(archive),PINNED_DNS_URL],
            check=True,timeout=185)
        require(sha(private(archive,root=False))==PINNED_DNS_ARCHIVE,'Candidate archive SHA mismatch')
        with zipfile.ZipFile(archive) as z:
            info=z.getinfo('olcrtc-ktalk-dns')
            require(64<=info.file_size<=MAX_BINARY,'Unexpected candidate size')
            raw=z.read(info)
        require(sha(raw)==PINNED_DNS_BINARY,'Candidate binary SHA mismatch')
        verify_elf(raw);candidate=folder/'candidate';candidate.write_bytes(raw)
        print('PINNED_KTALK_DNS_BINARY_VERIFIED',flush=True)
        if install:run(candidate,PINNED_DNS_BINARY)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--candidate',type=Path)
    parser.add_argument('--sha256')
    parser.add_argument('--rollback',type=Path)
    parser.add_argument('--install-pinned',action='store_true')
    parser.add_argument('--verify-pinned',action='store_true')
    args=parser.parse_args()
    os.umask(0o077)
    def interrupted(*_): raise KeyboardInterrupt
    for sig in (signal.SIGTERM,signal.SIGHUP): signal.signal(sig,interrupted)
    try:
        if args.install_pinned or args.verify_pinned:
            if args.install_pinned==args.verify_pinned or args.rollback or args.candidate or args.sha256: raise Stop('Choose one operation')
            pinned_candidate(args.install_pinned)
        elif args.rollback is not None and args.candidate is None and args.sha256 is None:rollback(args.rollback)
        elif args.rollback is None and args.candidate is not None and args.sha256 is not None:run(args.candidate,args.sha256)
        else: raise Stop('Choose candidate+SHA or rollback')
    except Stop as e: raise SystemExit(str(e))
    except BaseException as e: raise SystemExit('Deployment stopped ('+type(e).__name__+'); no raw details printed')
if __name__=='__main__': main()
