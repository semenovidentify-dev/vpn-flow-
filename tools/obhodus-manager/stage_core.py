#!/usr/bin/env python3
"""Root-only, offline staging of a reviewed olcRTC candidate.

No network downloads, no candidate execution, no service restart, and no
changes to the active binary, configuration, or key ring. The expected
candidate SHA-256 must come from an independently reviewed build.
"""
import argparse
import hashlib
import json
import os
import pathlib
import platform
import re
import shutil
import stat
import tempfile
import time

import manager as m

MAX_BINARY=256*1024*1024
MACHINES={'x86_64':62,'aarch64':183}

def sha256_file(path):
    digest=hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b''):
            digest.update(chunk)
    return digest.hexdigest()

def validate_elf(path,machine):
    info=path.lstat()
    if not stat.S_ISREG(info.st_mode) or not 64<=info.st_size<=MAX_BINARY:
        raise ValueError('Expected a regular, bounded ELF binary')
    with path.open('rb') as f: header=f.read(64)
    if header[:6]!=b'\x7fELF\x02\x01' or header[6]!=1:
        raise ValueError('Expected a little-endian 64-bit ELF')
    if int.from_bytes(header[16:18],'little') not in (2,3) or int.from_bytes(header[18:20],'little')!=MACHINES.get(machine):
        raise ValueError('ELF architecture or type mismatch')

def stage(candidate,expected_sha,review_ref,root):
    if not re.fullmatch('[a-f0-9]{64}',expected_sha):
        raise ValueError('An independently reviewed SHA-256 is required')
    if not re.fullmatch('[a-f0-9]{40}',review_ref):
        raise ValueError('A pinned source commit is required')
    if not m.ready() or not m.confirmed():
        raise ValueError('Current core and key-ring synchronization must be confirmed')
    initial=m.identity()
    current_hash=sha256_file(m.BIN)
    if current_hash!=(m.STATE/'attached').read_text().strip():
        raise ValueError('Installed binary differs from approved binary')
    if expected_sha==current_hash:
        raise ValueError('Candidate is identical to current binary')
    stats=m.read_stats()
    if not stats or stats.get('link')!='up':
        raise ValueError('Current carrier is not confirmed healthy')
    validate_elf(candidate,platform.machine())
    if not root.is_dir() or root.is_symlink() or root.stat().st_uid!=os.geteuid() or root.stat().st_mode&0o077:
        raise ValueError('Staging directory must be private and owned by the operator')
    folder=pathlib.Path(tempfile.mkdtemp(prefix='core-',dir=root))
    try:
        # Copy into a private directory before the final hash and ELF check.
        staged=folder/'candidate'
        shutil.copyfile(candidate,staged)
        staged.chmod(0o600)
        validate_elf(staged,platform.machine())
        if sha256_file(staged)!=expected_sha:
            raise ValueError('Candidate SHA-256 mismatch')
        backup=folder/'previous'
        shutil.copyfile(m.BIN,backup)
        backup.chmod(0o600)
        if sha256_file(backup)!=current_hash or sha256_file(m.BIN)!=current_hash or m.identity()!=initial or not m.confirmed():
            raise ValueError('Current core changed during staging')
        record={'status':'staged_only','created':int(time.time()),'source_commit':review_ref,
                'candidate_sha256':expected_sha,'previous_sha256':current_hash,
                'machine':platform.machine(),'identity':initial,
                'config_sha256':sha256_file(m.CONFIG)}
        # Do not back up or export credentials, user keys or stale access state.
        m.atomic(folder/'manifest.json',json.dumps(record,indent=2)+'\n')
        return folder
    except Exception:
        shutil.rmtree(folder)
        raise

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('candidate',type=pathlib.Path)
    parser.add_argument('--sha256',required=True)
    parser.add_argument('--source-commit',required=True)
    args=parser.parse_args()
    if os.geteuid()!=0: raise SystemExit('Run as root')
    os.umask(0o077)
    root=m.STATE/'core-staging'
    root.mkdir(mode=0o700,exist_ok=True)
    try: result=stage(args.candidate,args.sha256,args.source_commit,root)
    except (OSError,ValueError,TypeError,KeyError) as exc: raise SystemExit(str(exc))
    print('STAGED ONLY: '+str(result))
    print('No services restarted; no access keys changed.')

if __name__=='__main__': main()
