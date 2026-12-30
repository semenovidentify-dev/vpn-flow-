from pathlib import Path
import hashlib,json,sys,shutil
root=Path(sys.argv[1]);frozen=Path(sys.argv[2]);m=json.loads((Path(__file__).parent/'freeze/manifest.json').read_text());app=root/'androidApp'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(app/'src/main/jni/hev-socks5-tunnel/src/hev-obhodus-route.c')=='3b5f378d2229894cc4a2912b522708190fdc666b0b081ac207e6e4455c39d271'
dst=app/'src/main/jniLibs/arm64-v8a';dst.mkdir(parents=True,exist_ok=True)
for name in ['libhev-socks5-tunnel.so','libolcbox_tun2socks.so','libobhodus_youtube_dpi.so']:
 p=frozen/'native'/name;assert sha(p)==m['native_baseline_sha256']['lib/arm64-v8a/'+name];shutil.copyfile(p,dst/name)
core=root/'out/core';(core/'jniLibs/arm64-v8a').mkdir(parents=True,exist_ok=True)
p=frozen/'native/libghostlane_core.so';assert sha(p)==m['native_baseline_sha256']['lib/arm64-v8a/libghostlane_core.so'];shutil.copyfile(p,core/'jniLibs/arm64-v8a/libghostlane_core.so')
shutil.copytree(frozen/'core/kotlin',core/'kotlin',dirs_exist_ok=True);shutil.copyfile(frozen/'core/ghostlane-core-android.commit',core/'ghostlane-core-android.commit')
gradle=app/'build.gradle.kts';s=gradle.read_text();block='''    externalNativeBuild {
        ndkBuild {
            path = file("src/main/jni/Android.mk")
        }
    }'''
assert s.count(block)==1;gradle.write_text(s.replace(block,'    // RC37: authenticated prebuilt JNI via src/main/jniLibs.'))
print('AUTO114_IMMUTABLE_FOUR_BUILD_INPUTS_AND_FFI_BOUNDARY_PASS')
