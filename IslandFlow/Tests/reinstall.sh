#!/bin/bash
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" == true && "${RUNNER_ENVIRONMENT:-}" == github-hosted ]] || exit 2
cd "$(dirname "$0")/.."
mkdir -p telemetry-evidence
E="$PWD/telemetry-evidence"
DMG="$PWD/telemetry-dist/IslandFlow-0.3.4-arm64.dmg";ZIP="$PWD/telemetry-dist/IslandFlow-0.3.4-arm64.zip"
MOUNT="$RUNNER_TEMP/iflow-dmg";INSTALL="$RUNNER_TEMP/iflow-install/Applications";APP="$INSTALL/IslandFlow.app";PID=""
MANIFEST="$HOME/Library/Application Support/Google/Chrome/NativeMessagingHosts/media.semenov.islandflow.chrome.json"
CHROMIUM_MANIFEST="$HOME/Library/Application Support/Chromium/NativeMessagingHosts/media.semenov.islandflow.chrome.json"
TESTING_MANIFEST="$HOME/Library/Application Support/Google/ChromeForTesting/NativeMessagingHosts/media.semenov.islandflow.chrome.json"
cleanup() { if [[ -n "$PID" ]]; then kill "$PID" 2>/dev/null || true;fi
  rm -f "$MANIFEST" "$CHROMIUM_MANIFEST" "$TESTING_MANIFEST" # isolated CI Mac, no preexisting file (checked)
  defaults delete media.semenov.islandflow IslandFlow.mediaSource 2>/dev/null||true
  defaults delete media.semenov.islandflow IslandFlow.activityHidden 2>/dev/null||true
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
open -n "$APP"
for _ in {1..30}; do PID="$(pgrep -x IslandFlow|head -1||true)";[[ -n "$PID" ]]&&break;sleep .2;done
[[ -n "$PID" ]];sleep 2
[[ -z "$("$probe" window "$PID")" ]]
report "PASS: copied app actual entrypoint launches unobtrusively"
"$probe" status "$PID";sleep 1
xy="$("$probe" window "$PID"|head -1)";read -r x y w h <<<"$xy"
read -r px py <<<"$(python3 -c 'import sys;x,y=map(float,sys.argv[1:]);print(x+286,y+38)' "$x" "$y")"
"$probe" click "$px" "$py";sleep .4
screencapture -x "$E/source-chooser.png"
"$probe" ax "$PID" "Яндекс Музыка · Chrome";sleep .4
"$probe" ax "$PID" "Отмена";sleep .4
[[ ! -e "$MANIFEST" ]];report "PASS: Chrome setup cancel leaves no registration"
"$probe" status "$PID";sleep .6
xy="$("$probe" window "$PID"|head -1)";read -r x y w h <<<"$xy"
read -r px py <<<"$(python3 -c 'import sys;x,y=map(float,sys.argv[1:]);print(x+286,y+38)' "$x" "$y")"
"$probe" click "$px" "$py";sleep .4
"$probe" ax "$PID" "Яндекс Музыка · Chrome";sleep .4
"$probe" ax "$PID" "Настроить";sleep .4
screencapture -x "$E/chrome-guide.png"
"$probe" ax "$PID" "Позже";sleep .7
[[ -f "$MANIFEST" ]]
python3 - "$MANIFEST" "$APP" <<'PY'
import json,sys
m=json.load(open(sys.argv[1]))
assert m["allowed_origins"]==["chrome-extension://amdcpdjaeefeanbfhldhmngcadeijgne/"]
assert m["path"]==sys.argv[2]+"/Contents/MacOS/IslandFlow"
assert m["type"]=="stdio"
PY
report "PASS: actual setup UI registers exact app and one extension origin only"
# Playwright Chromium uses a different documented manifest folder than consumer Chrome.
mkdir -p "$(dirname "$CHROMIUM_MANIFEST")" "$(dirname "$TESTING_MANIFEST")"
cp "$MANIFEST" "$CHROMIUM_MANIFEST";cp "$MANIFEST" "$TESTING_MANIFEST"
mkdir -p "$RUNNER_TEMP/iflow-chrome-profile/NativeMessagingHosts"
cp "$MANIFEST" "$RUNNER_TEMP/iflow-chrome-profile/NativeMessagingHosts/media.semenov.islandflow.chrome.json"
export E APP PID probe
python3 Tests/native-host-smoke.py | tee -a "$E/result.txt"
python3 Tests/rapid-socket.py |tee -a "$E/result.txt"
# Standard native disconnect/reinstall flow in same instance.
"$probe" move 15 400;sleep .4
"$probe" context "$PID" "Chrome: отключить связь";sleep .4
"$probe" ax "$PID" "OK"||true
[[ ! -e "$MANIFEST" ]];report "PASS: registration removed"
"$probe" status "$PID";sleep .6
xy="$("$probe" window "$PID"|head -1)";read -r x y w h <<<"$xy"
read -r px py <<<"$(python3 -c 'import sys;x,y=map(float,sys.argv[1:]);print(x+286,y+38)' "$x" "$y")"
"$probe" click "$px" "$py";sleep .4
"$probe" ax "$PID" "Яндекс Музыка · Chrome";sleep .3
"$probe" ax "$PID" "Настроить";sleep .3
"$probe" ax "$PID" "Позже";sleep .5
[[ -f "$MANIFEST" ]];report "PASS: native registration re-created after disconnect without extra permissions"
python3 Tests/native-host-smoke.py |tee -a "$E/result.txt"
kill "$PID" 2>/dev/null||true;PID=""
rm -rf "$INSTALL/IslandFlow.app";[[ ! -e "$APP" ]];report "PASS: app bundle removed"
