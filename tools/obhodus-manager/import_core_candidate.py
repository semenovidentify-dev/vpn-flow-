#!/usr/bin/env python3
"""Import the reviewed online-capable build, with no VPN service changes."""
import argparse
import hashlib
import pathlib
import os
import re
import shutil
import stat
import tempfile
import zipfile

import manager as m
import stage_core as sc

ARCHIVE_SHA='84a8f1910892d76c80ae2c885d026bcf38c71f696532b1bca79270e8266037c7'
MANAGER_REV='243433ecd3db7370962a0719ee7ce4ba9c52b261'
UPSTREAM_REV='ae7455145c62294094c551569fae4165823b6ed2'
MAX_ARCHIVE=64*1024*1024
EXPECTED={'olcrtc','SHA256SUMS','build-info.txt','patch-stat.txt','upstream-revision.txt','manager-revision.txt','stats-benchmark.txt'}

def extract_verified(archive,dest,expected_archive_sha=ARCHIVE_SHA):
    info=archive.lstat()
    if not stat.S_ISREG(info.st_mode) or not 1<=info.st_size<=MAX_ARCHIVE:
        raise ValueError('Expected a bounded regular ZIP file')
    # Copy first to avoid a different file being read after verification.
    private=dest/'archive.zip'
    shutil.copyfile(archive,private)
    private.chmod(0o600)
    if private.stat().st_size>MAX_ARCHIVE or sc.sha256_file(private)!=expected_archive_sha:
        raise ValueError('CI artifact SHA-256 mismatch')
    with zipfile.ZipFile(private) as z:
        entries=z.infolist()
        if len(entries)!=len(EXPECTED) or {e.filename for e in entries}!=EXPECTED:
            raise ValueError('Unexpected or duplicate archive entries')
        for e in entries:
            limit=sc.MAX_BINARY if e.filename=='olcrtc' else 64*1024
            if e.is_dir() or e.file_size>limit or stat.S_ISLNK(e.external_attr>>16):
                raise ValueError('Invalid archive entry')
        def small(name): return z.read(name).decode('utf-8').strip()
        if small('upstream-revision.txt')!=UPSTREAM_REV or small('manager-revision.txt')!=MANAGER_REV:
            raise ValueError('Unexpected build provenance')
        match=re.fullmatch(r'([a-f0-9]{64})  olcrtc',small('SHA256SUMS'))
        if not match: raise ValueError('Invalid binary checksum manifest')
        candidate=dest/'olcrtc'
        with z.open('olcrtc') as inp,candidate.open('xb') as out:
            shutil.copyfileobj(inp,out)
        candidate.chmod(0o600)
        if sc.sha256_file(candidate)!=match[1]:
            raise ValueError('Binary checksum mismatch')
        return candidate,match[1]

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive',type=pathlib.Path)
    args=parser.parse_args()
    if os.geteuid()!=0: raise SystemExit('Run as root')
    os.umask(0o077)
    with tempfile.TemporaryDirectory(prefix='obhodus-import-') as tmp:
        candidate,sha=extract_verified(args.archive,pathlib.Path(tmp))
        with m.core_operation_lock():
            root=m.STATE/'core-staging'
            root.mkdir(mode=0o700,exist_ok=True)
            folder=sc.stage(candidate,sha,MANAGER_REV,root)
        print('VERIFIED AND STAGED ONLY:',folder.name)
        print('SHA256:',sha)
        print('No services restarted; no access keys changed.')

if __name__=='__main__': main()
