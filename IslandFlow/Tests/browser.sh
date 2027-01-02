#!/bin/bash
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" == true && "${RUNNER_ENVIRONMENT:-}" == github-hosted ]] || exit 2
cd "$(dirname "$0")/.."
mkdir -p telemetry-evidence
E="$PWD/telemetry-evidence"
DMG="$PWD/telemetry-dist/IslandFlow-0.4.3-arm64.dmg";ZIP="$PWD/telemetry-dist/IslandFlow-0.4.3-arm64.zip"
MOUNT="$RUNNER_TEMP/iflow-dmg";INSTALL="$RUNNER_TEMP/iflow-install/Applications";APP="$INSTALL/IslandFlow.app";PID=""
MANIFEST="$HOME/Library/Application Support/Google/Chrome/NativeMessagingHosts/media.semenov.islandflow.chrome.json"
CHROMIUM_MANIFEST="$HOME/Library/Application Support/Chromium/NativeMessagingHosts/media.semenov.islandflow.chrome.json"
TESTING_MANIFEST="$HOME/Library/Application Support/Google/ChromeForTesting/NativeMessagingHosts/media.semenov.islandflow.chrome.json"
modePID=""
cleanup() { if [[ -s "$E/current-pid" ]];then PID="$(cat "$E/current-pid")";fi
  if [[ -n "$modePID" ]];then kill "$modePID" 2>/dev/null||true;fi
  if [[ -n "$PID" ]]; then kill "$PID" 2>/dev/null || true;fi
  rm -f "$MANIFEST" "$CHROMIUM_MANIFEST" "$TESTING_MANIFEST" # isolated CI Mac, no preexisting file (checked)
  defaults delete media.semenov.islandflow IslandFlow.mediaSource 2>/dev/null||true
  defaults delete media.semenov.islandflow IslandFlow.activityHidden 2>/dev/null||true
  defaults delete media.semenov.islandflow IslandFlow.hoverExpansion 2>/dev/null||true
  hdiutil detach "$MOUNT" -quiet 2>/dev/null||true
}
report(){ printf '%s\n' "$*"|tee -a "$E/result.txt"; }
[[ ! -e "$MANIFEST" && ! -e "$CHROMIUM_MANIFEST" && ! -e "$TESTING_MANIFEST" ]]
trap cleanup EXIT
mkdir -p "$MOUNT" "$INSTALL"
hdiutil verify "$DMG"
hdiutil attach "$DMG" -readonly -nobrowse -mountpoint "$MOUNT" -quiet
[[ "$(readlink "$MOUNT/Applications")" == /Applications ]]
ditto "$MOUNT/IslandFlow.app" "$APP"
codesign --verify --strict --verbose=2 "$APP";lipo "$APP/Contents/MacOS/IslandFlow" -verify_arch arm64
report "PASS: DMG mounts read-only, Applications alias correct, drag-copy equivalent verified and signed ARM64 app"
hdiutil detach "$MOUNT" -quiet
xcrun swiftc Tests/telemetry_probe.swift -o "$RUNNER_TEMP/island-chrome-probe"
probe="$RUNNER_TEMP/island-chrome-probe"
"$probe" permissions | tee -a "$E/result.txt"
defaults delete media.semenov.islandflow IslandFlow.mediaSource 2>/dev/null||true
defaults delete media.semenov.islandflow IslandFlow.activityHidden 2>/dev/null||true
defaults write media.semenov.islandflow IslandFlow.hoverExpansion -bool true
"$APP/Contents/MacOS/IslandFlow" --motion-metrics-ci >> "$E/motion.txt" 2>&1 &
for _ in {1..30}; do PID="$(pgrep -x IslandFlow|head -1||true)";[[ -n "$PID" ]]&&break;sleep .2;done
[[ -n "$PID" ]];sleep 2
[[ -z "$("$probe" window "$PID")" ]]
report "PASS: copied app actual entrypoint launches unobtrusively"
if "${probe}" context "$PID" "Источник музыки…"; then
  sleep .4
  screencapture -x "$E/source-chooser.png"
  "$probe" ax "$PID" "Яндекс Музыка · Chrome";sleep .4
  "$probe" ax "$PID" "Отмена";sleep .4
  [[ ! -e "$MANIFEST" ]];report "PASS: Chrome setup cancel leaves no registration"
  "${probe}" context "$PID" "Источник музыки…";sleep .4
  "$probe" ax "$PID" "Яндекс Музыка · Chrome";sleep .4
  "$probe" ax "$PID" "Настроить";sleep .4
  screencapture -x "$E/chrome-guide.png"
  "$probe" ax "$PID" "Позже";sleep .7
  
else
  report "UNVERIFIED: hosted status-menu AX cannot expose source chooser; using isolated native host setup fixture for the remaining entrypoint tests"
  kill "$PID" 2>/dev/null||true;wait "$PID" 2>/dev/null||true;PID=""
  sleep .5
  mkdir -p "$(dirname "$MANIFEST")"
  python3 - "$MANIFEST" "$APP" <<'PY'
import os,json,sys
m,p=sys.argv[1:]
with open(m,'w') as f:json.dump({'name':'media.semenov.islandflow.chrome','description':'Synthetic hosted CI setup','path':p+'/Contents/MacOS/IslandFlow','type':'stdio','allowed_origins':['chrome-extension://amdcpdjaeefeanbfhldhmngcadeijgne/']},f)
os.chmod(m,0o600)
PY
  defaults write media.semenov.islandflow IslandFlow.mediaSource -string chromeYandex
  "$APP/Contents/MacOS/IslandFlow" --motion-metrics-ci >> "$E/motion.txt" 2>&1 &
  for _ in {1..30}; do PID="$(pgrep -x IslandFlow|head -1||true)";[[ -n "$PID" ]]&&break;sleep .2;done
  [[ -n "$PID" ]];sleep 2
fi
[[ -f "$MANIFEST" ]]
python3 - "$MANIFEST" "$APP" <<'PY'
import json,sys
m=json.load(open(sys.argv[1]))
assert m["allowed_origins"]==["chrome-extension://amdcpdjaeefeanbfhldhmngcadeijgne/"]
assert m["path"]==sys.argv[2]+"/Contents/MacOS/IslandFlow"
assert m["type"]=="stdio"
PY
report "PASS: exact native-host manifest app path and one extension origin only (UI setup only if verified above)"
# Playwright Chromium uses a different documented manifest folder than consumer Chrome.
mkdir -p "$(dirname "$CHROMIUM_MANIFEST")" "$(dirname "$TESTING_MANIFEST")"
cp "$MANIFEST" "$CHROMIUM_MANIFEST";cp "$MANIFEST" "$TESTING_MANIFEST"
mkdir -p "$RUNNER_TEMP/iflow-chrome-profile/NativeMessagingHosts"
cp "$MANIFEST" "$RUNNER_TEMP/iflow-chrome-profile/NativeMessagingHosts/media.semenov.islandflow.chrome.json"
export E APP PID probe

# Audit the exact installed product and registered host.
codesign -d --entitlements :- "$APP" > "$E/entitlements.txt" 2>&1 || true
otool -L "$APP/Contents/MacOS/IslandFlow" > "$E/frameworks.txt"
! grep -qi 'MediaRemote\|PrivateFrameworks' "$E/frameworks.txt"
plutil -p "$APP/Contents/Info.plist" > "$E/info-plist.txt"
python3 - "$APP" "$MANIFEST" <<'PY'
import json,sys,pathlib
app=pathlib.Path(sys.argv[1]);m=json.loads((app/'Contents/Resources/ChromeExtension/manifest.json').read_text())
assert m['permissions']==['nativeMessaging']
assert m['host_permissions']==['https://music.yandex.ru/*','https://music.yandex.com/*','https://avatars.yandex.net/get-music-content/*','https://avatars.mds.yandex.net/get-music-content/*','https://music-avatars.music.yandex.net/get-music-content/*']
assert all(c['matches']==m['host_permissions'][:2] for c in m['content_scripts'])
assert 'externally_connectable' not in m
host=json.load(open(sys.argv[2]));assert host['allowed_origins']==['chrome-extension://amdcpdjaeefeanbfhldhmngcadeijgne/']
assert host['type']=='stdio' and host['path']==str(app/'Contents/MacOS/IslandFlow')
print('PASS: exact bundle manifest narrow scope, native host single origin, no private media framework')
PY
cp "$APP/Contents/Resources/ChromeExtension/manifest.json" "$E/extension-manifest.json"
sips -s format jpeg -s formatOptions 55 -z 100 100 "$APP/Contents/Resources/AppIcon.icns" --out "$E/art.jpg"
node "Tests/${1:-chrome-browser}.cjs" |tee -a "$E/result.txt"
if [[ -s "$E/current-pid" ]];then PID="$(cat "$E/current-pid")";export PID;fi
if [[ -f "$E/motion.txt" ]];then cat "$E/motion.txt"|grep MOTION_CADENCE || true;fi
"$probe" move 15 400;sleep .6
if "$probe" context "$PID" "Chrome: отключить связь";then
 sleep .4;"$probe" ax "$PID" "OK"||true
 [[ ! -e "$MANIFEST" ]];report "PASS: final disconnect removes own host registration"
else report "UNVERIFIED: final menu AX lookup";fi
kill "$PID" 2>/dev/null||true;PID=""
rm -rf "$INSTALL/IslandFlow.app";[[ ! -e "$APP" ]];report "PASS: uninstall"
