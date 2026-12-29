"""Install only the two NDK outputs from the APK verified for this ABI."""
from pathlib import Path
import hashlib,sys,zipfile,json

abi,apk,*produced=sys.argv[1:]
assert abi in ('arm64-v8a','x86_64')
sha=lambda b:hashlib.sha256(b).hexdigest()
here=Path(__file__).resolve().parent
app=Path('upstream/androidApp')
with zipfile.ZipFile(apk) as z:
    pins=json.loads((here/'native.json').read_text())[abi]
    def inventory(archive):
        return {n:sha(archive.read(n)) for n in archive.namelist() if n.startswith('lib/') and n.endswith('.so')}
    assert inventory(z)==pins
    if produced:
        with zipfile.ZipFile(produced[0]) as out:
            assert inventory(out)==pins, inventory(out)
            assert all(out.namelist().count(n)==1 for n in pins)
            if abi=='arm64-v8a':
                assert z.read('assets/third_party/verified-awg-pins.json')==out.read('assets/third_party/verified-awg-pins.json')
        print('RC37_PACKAGED_NATIVE_EXACT',abi,len(pins))
    else:
        src=app/'src/main/jni/hev-socks5-tunnel/src/hev-obhodus-route.c'
        assert sha(src.read_bytes())=='3b5f378d2229894cc4a2912b522708190fdc666b0b081ac207e6e4455c39d271'
        dst=app/'src/main/jniLibs'/abi
        dst.mkdir(parents=True,exist_ok=True)
        for lib in ['libhev-socks5-tunnel.so','libolcbox_tun2socks.so']:
            (dst/lib).write_bytes(z.read('lib/'+abi+'/'+lib))
        gradle=app/'build.gradle.kts'
        block='''    externalNativeBuild {
        ndkBuild {
            path = file("src/main/jni/Android.mk")
        }
    }'''
        text=gradle.read_text()
        assert text.count(block)==1
        gradle.write_text(text.replace(block,'    // RC37: authenticated prebuilt JNI via src/main/jniLibs.'))
        print('RC37_NATIVE_REUSED',abi)
