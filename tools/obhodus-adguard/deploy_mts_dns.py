#!/usr/bin/env python3
"""Stage and activate the pinned opt-in MTS DNS core using existing Manager trial.
No change to room, keys, VPN config, KTalk/DION or host DNS. Confirm only after
the operator tests real MTS traffic. The Manager's existing 5-minute recovery
timer restores the previous binary if no confirmation arrives.
"""
import argparse
import hashlib
import os
from pathlib import Path
import platform
import re
import secrets
import socket
import stat
import struct
import subprocess
import sys
import tempfile
import zipfile

HOME=Path("/opt/obhodus-manager")
STATE=Path("/var/lib/obhodus-manager")
OPTIN=Path("/etc/obhodus-adguard-optin")
MARKER="enable-mtslink"
REF="01981d44611eaae3921f9a918e83f2e0f09da8fc"
ARCHIVE_SHA="8602b245e7a7f2bae3bb0759182753e0da91e69a4a3a8477abde101c18e0e482"
BINARY_SHA="af333920015a95d1139f3e829a2bfce037e30380364fbf794cb7eec9ad2db8db"
URL="https://nightly.link/semenovidentify-dev/vpn-flow-/actions/runs/51574153247/isolated-mts-egress-dns.zip"
HELPERS={"stage_core.py":"a43c37463e54f6ff97b83bd5242d77c9d7eee9d4c08112d98c14ef5ed2544461",
         "activate_core.py":"08a882cfb46873d434b80f5d1528bc17a1fb186bc4013f90fc7245e08f38d597"}
MAX_BINARY=100*1024**2
def require(cond,msg):
    if not cond: raise RuntimeError(msg)
def secure_dir(p):
    s=p.lstat()
    require(stat.S_ISDIR(s.st_mode) and s.st_uid==0 and not s.st_mode&0o022,"Unexpected directory ownership")
def read(p,limit=MAX_BINARY):
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd,"rb") as f:
        s=os.fstat(f.fileno())
        require(stat.S_ISREG(s.st_mode) and s.st_uid==0 and not s.st_mode&0o022 and s.st_size<=limit,"Unexpected file ownership or size")
        raw=f.read(limit+1);require(len(raw)<=limit,"Unexpected file size")
        return raw
def hash_bytes(raw):return hashlib.sha256(raw).hexdigest()
def helper(name,*args,capture=False):
    return subprocess.run([sys.executable,str(HOME/name),*map(str,args)],check=True,timeout=90,capture_output=capture,text=True)
def preflight(require_ktalk=True):
    require(os.geteuid()==0 and platform.machine()=="x86_64","Root AMD64 only")
    for p in (HOME,STATE,OPTIN):secure_dir(p)
    for n,h in HELPERS.items():
        require(hash_bytes(read(HOME/n,262144))==h,"Installed Manager helper version differs; no change")
    # KTalk is updated and has been user-tested first; its marker is present.
    if require_ktalk:
        require(read(OPTIN/"enable-ktalk",8)==b"1\n","Install/test KTalk DNS before MTS")
def dns_probe(name):
    qid=secrets.randbelow(65536)
    q=struct.pack("!HHHHHH",qid,0x100,1,0,0,0)+b"".join(bytes([len(x)])+x.encode("ascii") for x in name.split("."))+b"\x00\x00\x01\x00\x01"
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
        sock.settimeout(4);sock.connect(("127.0.0.1",53535));sock.sendall(q);r=sock.recv(65535)
    require(len(r)>=12 and r[:2]==q[:2],"Invalid local DNS")
    _,flags,qd,an,_,_=struct.unpack("!HHHHHH",r[:12])
    require(flags&0x8000 and qd==1,"Invalid DNS flags")
    return flags&15,an
def dns_ready():
    try:
        rc,an=dns_probe("example.com")
        return rc==0 and an>0 and dns_probe("doubleclick.net")==(3,0)
    except (OSError,RuntimeError):return False
def marker():
    p=OPTIN/MARKER
    require(not p.exists() and not p.is_symlink(),"MTS DNS marker already exists; no change")
    fd=os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o644)
    with os.fdopen(fd,"wb") as f:
        os.fchmod(f.fileno(),0o644);f.write(b"1\n");f.flush();os.fsync(f.fileno())
    return p
def download(folder):
    archive=folder/"candidate.zip"
    subprocess.run(["curl","-4","--fail","--silent","--show-error","--location",
        "--proto","=https","--proto-redir","=https","--max-redirs","5",
        "--retry","2","--retry-all-errors","--retry-max-time","120",
        "--connect-timeout","10","--max-time","90","--max-filesize",str(MAX_BINARY),
        "-o",str(archive),URL],check=True,timeout=185)
    raw=archive.read_bytes()
    require(len(raw)<=MAX_BINARY and hash_bytes(raw)==ARCHIVE_SHA,"Archive SHA mismatch")
    with zipfile.ZipFile(archive) as z:
        info=z.getinfo("olcrtc-mts-dns")
        require(64<=info.file_size<=MAX_BINARY,"Unexpected candidate")
        raw=z.read(info)
    require(hash_bytes(raw)==BINARY_SHA and raw[:6]==b"\x7fELF\x02\x01" and struct.unpack_from("<H",raw,18)[0]==62,"Binary SHA/architecture mismatch")
    p=folder/"candidate";p.write_bytes(raw)
    print("PINNED_MTS_DNS_BINARY_VERIFIED",flush=True)
    return p
def trial(candidate):
    preflight()
    require(dns_ready(),"Private AdGuard unavailable; no change")
    require(not (STATE/"core-trial.json").exists(),"Another Manager core trial is pending")
    result=helper("stage_core.py",candidate,"--sha256",BINARY_SHA,"--source-commit",REF,capture=True)
    lines=[x for x in result.stdout.splitlines() if x.startswith("STAGED ONLY: ")]
    require(len(lines)==1,"Staging result not recognized; no activation")
    folder=Path(lines[0].removeprefix("STAGED ONLY: "))
    require(folder.parent==STATE/"core-staging" and re.fullmatch(r"core-[A-Za-z0-9_]+",folder.name),"Unexpected staging folder")
    require(dns_ready(),"Private DNS unavailable before activation")
    flag=marker()
    try:
        helper("activate_core.py","activate",folder.name)
    except Exception:
        # The existing helper owns the rollback timer and the old binary;
        # remove our opt-in marker and let the existing recovery complete.
        flag.unlink(missing_ok=True)
        raise
    print("MTS DNS TRIAL READY; Manager automatic rollback armed. Test real MTS connection and confirm within 5 minutes.",flush=True)
def confirm():
    preflight(False)
    require(read(OPTIN/MARKER,8)==b"1\n" and dns_ready(),"MTS private DNS not healthy")
    helper("activate_core.py","confirm","--operator-verified")
    print("MTS DNS CONFIRMED; previous binary backup retained",flush=True)
def rollback():
    preflight(False)
    if not (STATE/'core-trial.json').exists():
        require(read(STATE/'attached',128).decode().strip()!=BINARY_SHA,'MTS candidate already confirmed; a separate reviewed downgrade is required')
    # Existing Manager rollback restores only the known prior binary; the
    # marker can be removed even when the automatic timer already fired.
    helper("activate_core.py","rollback")
    require(read(STATE/"attached",128).decode().strip()!=BINARY_SHA,"Previous binary not restored; marker preserved")
    p=OPTIN/MARKER
    if p.exists():
        require(read(p,8)==b"1\n","Unexpected marker")
        p.unlink()
    print("MTS DNS TRIAL ROLLED BACK; old binary unchanged by marker",flush=True)
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=("verify-pinned","trial","confirm","rollback"))
    a=parser.parse_args();os.umask(0o077)
    if a.action=="confirm":confirm()
    elif a.action=="rollback":rollback()
    else:
        with tempfile.TemporaryDirectory(prefix="obhodus-mts-dns-") as td:
            c=download(Path(td))
            if a.action=="trial":trial(c)
if __name__=="__main__":
    try:main()
    except Exception as e:
        print("MTS DNS operation stopped: "+type(e).__name__+": "+str(e),file=sys.stderr)
        raise SystemExit(1)
