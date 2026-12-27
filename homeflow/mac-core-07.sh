#!/bin/bash
set -euo pipefail
umask 077
export CGO_ENABLED=1 MACOSX_DEPLOYMENT_TARGET=13.0
sw_vers
uname -m
go version
go test -count=1 -run '^TestV22VoiceUI$' .
app="$RUNNER_TEMP/Home Flow.app"
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
python3 make_icon.py "$app/Contents/Resources/HomeFlow.icns"
python3 - "$app" <<'PY'
import plistlib,sys
from pathlib import Path
p=plistlib.loads(Path('Info.plist').read_bytes())
p.update(CFBundleVersion='24.1.407',CFBundleShortVersionString='24.1.407',HomeFlowBuildID='24.1-audit.9-mac07',
    LSMinimumSystemVersion='13.0',LSUIElement=False,NSAppTransportSecurity={'NSAllowsLocalNetworking':True},
    NSMicrophoneUsageDescription='Home Flow использует микрофон для голосовых команд.',
    NSLocalNetworkUsageDescription='Подключение к выбранным устройствам в локальной сети.')
(Path(sys.argv[1])/'Contents/Info.plist').write_bytes(plistlib.dumps(p))
PY
bin="$app/Contents/MacOS/HomeFlow"
build(){
  go build -mod=readonly -trimpath -buildvcs=false -ldflags="-s -w -X main.homeFlowBuildID=24.1-audit.9-mac07" -o "$bin" .
  codesign --force --sign - --timestamp=none "$app"
  codesign --verify --strict --verbose=2 "$app"
  file "$bin"
}
build
python3 - "$bin" <<'PY'
from pathlib import Path
import hashlib,os,subprocess,sys,tempfile
# Local, synthetic HTML only. No account, external requests or microphone access.
html=b'''<!doctype html><meta name="homeflow-host" content="24.1"><script>
const token="__LOCAL_TOKEN__",key="__LOCAL_KEY__";
onload=async()=>{
 const v=await webkit.messageHandlers.window.postMessage("status");
 if(!v.regular||!v.visible||!isSecureContext||!navigator.mediaDevices?.getUserMedia||!window.AudioContext||!window.Worker||key)return;
 if((await fetch('/')).status!==403)return;
 const headers={'X-Home-Flow':token};
 if(await (await fetch('/data',{method:'POST',headers})).text()!=='sample')return;
 if((await fetch('/window_ready',{method:'POST',headers})).status!==204)return;
 const worker=new Worker('/worker.js');
 worker.onmessage=async e=>{if(e.data===42)await fetch('/exit',{method:'POST',headers})};
 worker.postMessage(41);
};
</script>''' + b' '*4200
with tempfile.TemporaryDirectory() as home:
 root=Path(home)/'Library/Application Support/Home Flow/Mac07'
 root.mkdir(parents=True,mode=0o700)
 for n,data in {'index.html':html,'index.html.sha256':hashlib.sha256(html).hexdigest().encode(),
                'worker.js':b'onmessage=e=>postMessage(e.data+1)','data.bin':b'sample'}.items():
  (root/n).write_bytes(data)
  (root/n).chmod(0o600)
 p=subprocess.Popen([sys.argv[1]],env=dict(os.environ,HOME=home,GEMINI_API_KEY=''))
 try:
  assert p.wait(timeout=45)==0
  import json
  identity=json.loads((root/'ready.json').read_text())
  assert identity==dict(pid=p.pid,ui=hashlib.sha256(html).hexdigest(),build='24.1-audit.9-mac07')
  assert (root.parent/'startup.log').is_file()
 except BaseException:
  p.kill();p.wait()
  if (root.parent/'startup.log').exists():print((root.parent/'startup.log').read_text()[-900:])
  raise
 print('AppKit + WebKit secure local page, isolated worker and HTTP exit passed')
PY
if [[ "$(uname -m)" == x86_64 ]]; then
 sdk=$(xcrun --sdk macosx --show-sdk-path)
 export GOOS=darwin GOARCH=arm64
 export CC="$(xcrun --sdk macosx --find clang) -arch arm64 -isysroot $sdk"
 export CXX="$(xcrun --sdk macosx --find clang++) -arch arm64 -isysroot $sdk"
 export CGO_CFLAGS="-arch arm64 -isysroot $sdk" CGO_LDFLAGS="-arch arm64 -isysroot $sdk"
 build
fi
test "$(lipo -archs "$bin")" = arm64
ditto -c -k --norsrc --keepParent "$app" "$RUNNER_TEMP/HomeFlowCore07.zip"
shasum -a 256 "$bin" "$RUNNER_TEMP/HomeFlowCore07.zip"
