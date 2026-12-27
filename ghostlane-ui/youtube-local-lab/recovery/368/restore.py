#!/usr/bin/env python3
"""Offline review of the Android and Rust snapshots in a fresh directory.

The two original source ZIPs and this repository are sufficient. No device,
account, release keys, or network access required. Does not build an APK.
"""
import argparse
import hashlib
import io
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import zipfile

HERE = Path(__file__).resolve().parent
EXPECTED = {
    # These hashes attest to the file contents and paths, not timestamps.
    'app367': (572, 'a63f5568151e7429805d33e575b8ef5652795bd4f6785e603e1d91db064d02ac'),
    'core355': (1678, 'ac32c248798b53118aa9bb1106e979112b42449595a68643d44fa71cf2a3c58e'),
    'core367': (1678, '28d1c67c37f30929ddfd6624ba004f2999c98bc091d7b70e113c5291e78f0cfd'),
    'core368': (1678, '2801df26d3918307b9210ca8eb22353097931283bae06458d5c7f17beafa22f2'),
    'app368': (577, 'b2776efbce097722a8c79f2fb45f43cf87d952d0ec02eeae452e910925ad7ae5'),
}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def verify(root, stage):
    digest = hashlib.sha256()
    paths = sorted(p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file())
    for name in paths:
        digest.update((sha((root / name).read_bytes()) + '  ' + name + '\n').encode())
    if (len(paths), digest.hexdigest()) != EXPECTED[stage]:
        raise ValueError(f"{stage} source mismatch")
    print(stage, len(paths), digest.hexdigest(), flush=True)

def unpack(src, expected, archive, dst):
    data = src.read_bytes()
    if sha(data) != expected:
        raise ValueError(f"unexpected {src.name}")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        buf = z.read(archive)
    with tarfile.open(fileobj=io.BytesIO(buf), mode='r:gz') as t:
        for entry in t:
            path = (dst / entry.name).resolve()
            if not path.is_relative_to(dst):
                raise ValueError("outside source directory")
            if entry.isdir():
                continue
            if not entry.isfile():
                raise ValueError("nonregular input")
            path.parent.mkdir(parents=True, exist_ok=True)
            with t.extractfile(entry) as source, path.open('xb') as f:
                shutil.copyfileobj(source, f)

def run(script, *args):
    subprocess.run([sys.executable, '-I', script, *args], check=True)

def restore(source, out):
    if sys.flags.optimize:
        raise ValueError("run without -O")
    out.mkdir()
    apk = out / 'android'
    core = out / 'rust'
    unpack(source / '367-effective-app-source.zip',
           '8e4e18004f3fd00f20e7b327c48e9ee939556c09a847159bbc0553244b3139b0',
           'source.tar.gz', apk)
    unpack(source / '355-effective-native-source.zip',
           'ab4001cf69c1bc0766d01a5fbeca6319513c113a2b1ea50dd0c690b45082462a',
           'effective-native-source.tar.gz', core)
    verify(apk, 'app367')
    verify(core, 'core355')
    for mode in ('test', 'candidate'):
        run(HERE.parent / 'prepare_stale_receive_358.py', core, mode)
    verify(core, 'core367')
    for mode in ('test', 'apply'):
        run(HERE / 'cancel.py', core, mode)
    run(HERE / 'android.py', apk)
    verify(core, 'core368')
    verify(apk, 'app368')

if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('source', type=Path, help='source/ from the original 367 handoff')
    cli.add_argument('out', type=Path, help='a new directory that does not exist')
    args = cli.parse_args()
    restore(args.source.resolve(), args.out.resolve())
