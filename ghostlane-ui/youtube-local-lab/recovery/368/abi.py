"""Offline dynamic-import check on every ELF in the actual Android package.
Examine strong references only. This cannot test Java API usage or a device.
"""
from pathlib import Path
import tempfile
import zipfile
import subprocess
import re
import sys
import hashlib

def elf(*args):
    return subprocess.check_output(['readelf', '-W', *args], text=True)

def symbols(path):
    needed = re.findall(r'\(NEEDED\).*?\[(.*?)\]', elf('-d', path))
    assert needed
    return needed

def dynsym(path):
    imports, exports = set(), set()
    for line in elf('--dyn-syms', path).splitlines():
        bits = line.split()
        if len(bits)<8 or not bits[0][:-1].isdigit():
            continue
        _, _, _, kind, binding, visibility, index, name = bits[:8]
        key = name.split('@')[0]
        if index=='UND':
            if binding=='GLOBAL':
                imports.add(key)
        elif binding in ('GLOBAL','WEAK') and visibility in ('DEFAULT','PROTECTED'):
            exports.add(key)
    return imports, exports

def main(package, ndk, root):
    assert not sys.flags.optimize
    assert hashlib.sha256(package.read_bytes()).hexdigest()=='a6ad639ecb8aa25acf7ccf697f3f1890a63bada5ce4312ae1728dd65d8d683a4'
    local={}
    with zipfile.ZipFile(package) as z:
        for name in z.namelist():
            if not name.endswith('.so'):
                continue
            assert re.fullmatch(r'lib/arm64-v8a/lib[\w.-]+\.so',name)
            dest=root/Path(name).name
            assert not dest.exists()
            dest.write_bytes(z.read(name))
            local[dest.name]=dest
    assert len(local)==9
    required={n:symbols(p) for n,p in local.items()}
    snapshot={n:dynsym(p) for n,p in local.items()}
    print("PACKAGE_STRONG_ELF_REFERENCES", {n:len(v[0]) for n,v in snapshot.items()})
    assert all(v[0] for v in snapshot.values())
    failed=[]
    for level in ('24','26','29','33','35'):
        sysroot=ndk/'toolchains/llvm/prebuilt/linux-x86_64/sysroot/usr/lib/aarch64-linux-android'/level
        assert sysroot.is_dir()
        system={n:dynsym(sysroot/n)[1] for libs in required.values() for n in libs if n not in local}
        assert all(system.values())
        for name,dependencies in required.items():
            exports=set()
            for dep in dependencies:
                exports.update(system[dep] if dep in system else snapshot[dep][1])
            missing=snapshot[name][0]-exports
            if missing:
                print("MISSING",level,name,sorted(missing))
                failed.append((level,name))
        print("NDK_SYMBOL_NAMES",level,"checked",len(snapshot),"missing_in",sum(a==level for a,b in failed))
    assert not failed, failed
    print("ANDROID_DIRECT_IMPORTS_24_26_29_33_35 PASS")

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        main(Path(sys.argv[1]),Path(sys.argv[2]),Path(tmp))
