#!/usr/bin/env python3
"""Independent, fail-closed RC APK checks. Offline mode is NOT a release gate."""
import argparse
import hashlib
import re
import struct
import subprocess
import zipfile
from pathlib import Path

PAGE = 16384
CORE = 'lib/arm64-v8a/libghostlane_core.so'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check_elf(data, name):
    require(len(data) >= 64 and data[:6] == b'\x7fELF\x02\x01', f'{name}: not ELF64 LE')
    require(struct.unpack_from('<H', data, 18)[0] == 183, f'{name}: not AArch64')
    require(struct.unpack_from('<H', data, 16)[0] == 3, f'{name}: not ET_DYN')
    off = struct.unpack_from('<Q', data, 32)[0]
    size, count = struct.unpack_from('<HH', data, 54)
    require(size >= 56 and count > 0 and off + size * count <= len(data), f'{name}: invalid program headers')
    loads = 0
    for i in range(count):
        kind, _, pos, addr, _, filesz, memsz, alignment = struct.unpack_from('<IIQQQQQQ', data, off + i * size)
        if kind != 1:
            continue
        loads += 1
        require(alignment >= PAGE and alignment & (alignment - 1) == 0, f'{name}: invalid PT_LOAD alignment')
        require((pos - addr) % alignment == 0, f'{name}: incongruent declared PT_LOAD alignment')
        require(filesz <= memsz and pos + filesz <= len(data), f'{name}: invalid PT_LOAD extent')
    require(loads > 0, f'{name}: no PT_LOAD')
    return loads


def verify_archive(path, expected_sha, expected_core):
    digest = sha(path.read_bytes())
    require(digest == expected_sha.lower(), 'APK SHA256 mismatch')
    with zipfile.ZipFile(path) as apk, path.open('rb') as raw:
        entries = apk.infolist()
        names = [entry.filename for entry in entries]
        require(len(names) == len(set(names)), 'duplicate ZIP entry')
        require({'AndroidManifest.xml', 'classes.dex', CORE} <= set(names), 'missing manifest, DEX or core')
        require(apk.testzip() is None, 'CRC mismatch')
        libs = [e for e in entries if e.filename.startswith('lib/') and e.filename.endswith('.so')]
        require(all(re.fullmatch(r'lib/arm64-v8a/[^/]+\.so', e.filename) for e in libs), 'unexpected native ABI or path')
        require(sha(apk.read(CORE)) == expected_core.lower(), 'core SHA256 mismatch')
        segments = compressed = 0
        for entry in libs:
            segments += check_elf(apk.read(entry), entry.filename)
            if entry.compress_type == zipfile.ZIP_STORED:
                raw.seek(entry.header_offset)
                header = raw.read(30)
                require(header[:4] == b'PK\x03\x04' and len(header) == 30, 'invalid ZIP local header')
                n, extra = struct.unpack_from('<HH', header, 26)
                require((entry.header_offset + 30 + n + extra) % PAGE == 0, f'{entry.filename}: unaligned stored native library')
            else:
                require(entry.compress_type == zipfile.ZIP_DEFLATED, 'unsupported native compression')
                compressed += 1
        return len(entries), len(libs), segments, compressed


def sdk_output(tools, name, *args):
    return subprocess.check_output([str(tools / name), *map(str, args)], text=True, stderr=subprocess.STDOUT)


def verify_sdk(path, tools, package, version, version_code, cert, compressed):
    badging = sdk_output(tools, 'aapt', 'dump', 'badging', path)
    line = next((x for x in badging.splitlines() if x.startswith('package: ')), '')
    for key, expected in [('name', package), ('versionName', version), ('versionCode', version_code)]:
        require(re.search(rf"\b{key}='([^']*)'", line) is not None, f'missing {key}')
        require(re.search(rf"\b{key}='([^']*)'", line).group(1) == expected, f'{key} mismatch')
    require('application-debuggable' not in badging, 'debuggable APK')
    manifest = sdk_output(tools, 'aapt', 'dump', 'xmltree', path, 'AndroidManifest.xml')
    if compressed:
        require(not re.search(r'android:extractNativeLibs[^\n]*\(type 0x12\)0x0\b', manifest), 'compressed native libraries with extraction disabled')
    sig = sdk_output(tools, 'apksigner', 'verify', '--verbose', '--print-certs', path)
    certs = re.findall(r'(?m)^Signer #\d+ certificate SHA-256 digest: ([0-9a-fA-F]+)\s*$', sig)
    require(len(certs) == 1 and certs[0].lower() == cert.lower(), 'signer fingerprint mismatch')
    require('Verified using v2 scheme (APK Signature Scheme v2): true' in sig, 'v2 signature missing')
    require('Verified using v3 scheme (APK Signature Scheme v3): true' in sig, 'v3 signature missing')
    sdk_output(tools, 'zipalign', '-c', '-P', '16', '4', path)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('apk', type=Path)
    p.add_argument('--sha256', required=True)
    p.add_argument('--core-sha256', required=True)
    p.add_argument('--offline', action='store_true', help='archive checks only; never certifies RC')
    p.add_argument('--sdk-tools', type=Path)
    p.add_argument('--package', default='org.proofkit.app.vpnflowpixel356')
    p.add_argument('--version')
    p.add_argument('--version-code')
    p.add_argument('--signer-sha256')
    a = p.parse_args()
    if not a.offline and not all((a.sdk_tools, a.version, a.version_code, a.signer_sha256)):
        p.error('strict mode requires SDK tools, version, version-code and independently pinned signer digest')
    counts = verify_archive(a.apk, a.sha256, a.core_sha256)
    print('ARCHIVE PASS: entries=%d ARM64_libs=%d PT_LOAD=%d compressed_libs=%d' % counts)
    if a.offline:
        print('OFFLINE ONLY: package/signature/SDK zipalign not verified; not RC approval')
        return
    verify_sdk(a.apk, a.sdk_tools, a.package, a.version, a.version_code, a.signer_sha256, counts[-1])
    print('SDK PACKAGE/SIGNER/ZIPALIGN PASS; device acceptance still required')


if __name__ == '__main__':
    main()
