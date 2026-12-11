#!/usr/bin/env python3
"""Root-only trial activation. Never called by the web handler."""
import argparse
import json
import os
import pathlib
import platform
import re
import shutil
import stat
import subprocess
import tempfile
import time

import manager as m
from stage_core import sha256_file, validate_elf

TIMER='obhodus-core-rollback.timer'
SERVICE='obhodus-core-rollback.service'
SCRIPT=pathlib.Path('/opt/obhodus-manager/activate_core.py')
UNITS=pathlib.Path('/etc/systemd/system')
TRIAL_SECONDS=300

def marker():
    return m.STATE/'core-trial.json'

def lock():
    return m.core_operation_lock()

def run(*args):
    subprocess.run(args,check=True,timeout=60)

def pending():
    p=marker()
    if not p.exists(): return None
    d=json.loads(p.read_text())
    if not isinstance(d,dict) or not re.fullmatch(r'core-[A-Za-z0-9_]+',d.get('folder','')):
        raise ValueError('Invalid trial marker')
    return d

def private_folder(name):
    if not re.fullmatch(r'core-[A-Za-z0-9_]+',name): raise ValueError('Invalid staging name')
    root=m.STATE/'core-staging'
    p=root/name
    for d in (root,p):
        st=d.lstat()
        if not stat.S_ISDIR(st.st_mode) or st.st_uid!=os.geteuid() or st.st_mode&0o077:
            raise ValueError('Unsafe staging directory')
    return p

def manifest(folder):
    d=json.loads((folder/'manifest.json').read_text())
    for k in ('candidate_sha256','previous_sha256','config_sha256'):
        if not re.fullmatch('[a-f0-9]{64}',d.get(k,'')): raise ValueError('Invalid manifest')
    if d.get('machine')!=platform.machine(): raise ValueError('Staged architecture differs from this host')
    if d.get('status')!='staged_only': raise ValueError('Not a staged candidate')
    for name,key in (('candidate','candidate_sha256'),('previous','previous_sha256')):
        p=folder/name
        validate_elf(p,d.get('machine'))
        if sha256_file(p)!=d[key]: raise ValueError('Staged binary hash mismatch')
    return d

def replace_binary(src,expected):
    # Same-filesystem atomic replacement; never truncate a running executable.
    info=m.BIN.lstat()
    if not stat.S_ISREG(info.st_mode): raise ValueError('Unexpected live binary type')
    fd,tmp=tempfile.mkstemp(prefix='.olcrtc-',dir=m.BIN.parent)
    try:
        with os.fdopen(fd,'wb') as out,src.open('rb') as inp:
            shutil.copyfileobj(inp,out)
            out.flush()
            os.fchown(out.fileno(),info.st_uid,info.st_gid)
            os.fchmod(out.fileno(),stat.S_IMODE(info.st_mode))
            os.fsync(out.fileno())
        if sha256_file(pathlib.Path(tmp))!=expected: raise ValueError('Replacement hash mismatch')
        os.replace(tmp,m.BIN)
        d=os.open(m.BIN.parent,os.O_DIRECTORY)
        try: os.fsync(d)
        finally: os.close(d)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def arm(deadline):
    if not SCRIPT.is_file(): raise ValueError('Install the root-only recovery script first')
    when=time.strftime('%Y-%m-%d %H:%M:%S UTC',time.gmtime(deadline))
    service='[Unit]\nDescription=Obhodus core trial rollback\n[Service]\nType=oneshot\nExecStart=/usr/bin/python3 '+str(SCRIPT)+' rollback\nRestart=on-failure\nRestartSec=15s\n'
    timer='[Unit]\nDescription=Obhodus core rollback deadline\n[Timer]\nOnCalendar='+when+'\nPersistent=true\nAccuracySec=1s\nUnit='+SERVICE+'\n[Install]\nWantedBy=timers.target\n'
    for name,body in ((SERVICE,service),(TIMER,timer)):
        m.atomic(UNITS/name,body)
        (UNITS/name).chmod(0o644)
    run('systemctl','daemon-reload')
    run('systemctl','enable',TIMER)
    run('systemctl','restart',TIMER)
    if not m.active(TIMER): raise ValueError('Rollback timer not active')

def disarm():
    run('systemctl','disable','--now',TIMER)

def clear_marker():
    marker().unlink(missing_ok=True)
    fd=os.open(m.STATE,os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)

def healthy(expected,require_sessions=False):
    d=m.diagnostic()
    if not all(d.get(k) for k in ('vpn_active','expected_active_binary','expected_active_config','ring_configured')):
        return False
    if d.get('binary_sha256')!=expected: return False
    stats=m.read_stats()
    return bool(stats and stats.get('link')=='up' and (not require_sessions or m.online_counts(stats) is not None))

def rollback_locked(trial):
    folder=private_folder(trial['folder'])
    # Recovery depends ONLY on previous binary, not a readable candidate.
    old=trial['previous_sha256']
    if not re.fullmatch('[a-f0-9]{64}',old) or sha256_file(folder/'previous')!=old:
        raise ValueError('Recovery copy failed integrity check')
    current=sha256_file(m.BIN)
    if current not in (old,trial['candidate_sha256']):
        raise ValueError('Unrecognized installed binary; manual recovery required')
    if current!=old: replace_binary(folder/'previous',old)
    m.atomic(m.STATE/'attached',old+'\n')
    m.record_pending()
    run('systemctl','restart',m.SERVICE)
    if not m.active(m.SERVICE): raise ValueError('Previous core failed to start')
    # Never restore old key-ring or config snapshots.
    clear_marker()
    disarm()

def activate(name):
    with lock():
        if pending(): raise ValueError('A trial is already pending')
        folder=private_folder(name)
        d=manifest(folder)
        if not m.ready() or not m.confirmed() or not healthy(d['previous_sha256']):
            raise ValueError('Current core is not confirmed healthy')
        if m.identity()!=d['identity'] or sha256_file(m.CONFIG)!=d['config_sha256']:
            raise ValueError('Current core or config changed; stage again')
        deadline=int(time.time())+TRIAL_SECONDS
        trial={'folder':name,'deadline':deadline,'previous_sha256':d['previous_sha256'],'candidate_sha256':d['candidate_sha256']}
        # Arm before writing a marker or replacing the binary. An orphaned
        # timer does nothing when no marker exists.
        arm(deadline)
        if int(time.time())>=deadline-60 or m.identity()!=d['identity'] or sha256_file(m.CONFIG)!=d['config_sha256']:
            disarm()
            raise ValueError('Preflight changed or insufficient trial time')
        m.atomic(marker(),json.dumps(trial))
        try:
            m.record_pending()
            replace_binary(folder/'candidate',d['candidate_sha256'])
            run('systemctl','restart',m.SERVICE)
            if not m.active(m.SERVICE): raise ValueError('Candidate failed to start')
        except Exception:
            rollback_locked(trial)
            raise
        # Attached hash deliberately stays old until manual confirmation.
        return deadline

def rollback():
    with lock():
        trial=pending()
        if trial: rollback_locked(trial)

def confirm():
    with lock():
        trial=pending()
        if not trial: raise ValueError('No pending trial')
        if int(time.time())>=trial['deadline']: raise ValueError('Trial deadline expired; rollback required')
        if not healthy(trial['candidate_sha256'],require_sessions=True):
            raise ValueError('Candidate carrier or session endpoint not healthy')
        if sha256_file(m.CONFIG)!=manifest(private_folder(trial['folder']))['config_sha256']:
            raise ValueError('Configuration changed during trial')
        # Confirm actual SIGHUP acknowledgement before opening management.
        m.resync()
        if int(time.time())>=trial['deadline']: raise ValueError('Deadline expired during verification')
        m.atomic(m.STATE/'attached',trial['candidate_sha256']+'\n')
        clear_marker()
        disarm()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['activate','confirm','rollback'])
    parser.add_argument('folder',nargs='?')
    parser.add_argument('--operator-verified',action='store_true')
    args=parser.parse_args()
    if os.geteuid()!=0: raise SystemExit('Run as root')
    os.umask(0o077)
    if args.action=='activate':
        if not args.folder: parser.error('Staging folder required')
        print('Trial deadline:',activate(args.folder))
    elif args.action=='confirm':
        if not args.operator_verified: parser.error('Verify real VPN traffic and reconnect first; then use --operator-verified')
        confirm()
    else: rollback()

if __name__=='__main__': main()
