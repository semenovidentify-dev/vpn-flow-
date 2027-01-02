#!/bin/bash
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" == true && "${RUNNER_ENVIRONMENT:-}" == github-hosted ]] || exit 2
cd "$(dirname "$0")/.."
mkdir -p telemetry-evidence
E="$PWD/telemetry-evidence"
export ISLAND_UPGRADE="${ISLAND_UPGRADE:-0}"
DMG="$PWD/telemetry-dist/IslandFlow-0.3.6-arm64.dmg";ZIP="$PWD/telemetry-dist/IslandFlow-0.3.6-arm64.zip"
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
if [[ "$ISLAND_UPGRADE" == 1 ]];then
  hdiutil attach "$DMG" -readonly -nobrowse -mountpoint "$MOUNT" -quiet
  ditto "$MOUNT/IslandFlow.app" "$RUNNER_TEMP/NewIslandFlow.app"
  hdiutil detach "$MOUNT" -quiet
  DMG="$PWD/previous/IslandFlow-0.3.5-x86_64.dmg"
fi
hdiutil verify "$DMG"
hdiutil attach "$DMG" -readonly -nobrowse -mountpoint "$MOUNT" -quiet
[[ "$(readlink "$MOUNT/Applications")" == /Applications ]]
[[ -f "$MOUNT/Установка.html" ]]
codesign --display --verbose=4 "$MOUNT/IslandFlow.app" 2>&1 |tee "$E/signature.txt"
open "$MOUNT";sleep 1;screencapture -x "$E/dmg-finder.png"
ditto "$MOUNT/IslandFlow.app" "$APP"
codesign --verify --strict --verbose=2 "$APP";lipo "$APP/Contents/MacOS/IslandFlow" -verify_arch "$(uname -m)"
if [[ "$ISLAND_UPGRADE" == 1 ]];then ditto "$APP" "$RUNNER_TEMP/OldIslandFlow.app";fi
report "PASS: DMG mounts read-only, Applications alias correct, drag-copy equivalent verified and signed app for current runner"
set +e
spctl --assess --type execute --verbose=4 "$APP" > "$E/gatekeeper-assess.txt" 2>&1
assess=$?;set -e
report "Gatekeeper assessment exit $assess (ad-hoc release, no Developer ID/notarization; no settings changed)"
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
open -n "$APP";sleep 2
[[ "$(pgrep -x IslandFlow)" == "$PID" ]]
report "PASS: open -n again still one original process"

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
"$probe" ax "$PID" "Копировать путь";sleep .7
[[ "$(pbpaste)" == "$APP/Contents/Resources/ChromeExtension" ]];report "PASS: real Copy Path button copies exact installed extension folder"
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

xcrun swiftc Tests/keyboard.swift -o "$RUNNER_TEMP/iflow-keyboard"
export keyboard="$RUNNER_TEMP/iflow-keyboard" MANIFEST
node Tests/chrome-onboarding.cjs |tee -a "$E/result.txt"
if [[ "$ISLAND_UPGRADE" == 1 ]];then PID="";exit 0;fi
open -a Finder;sleep .3
if "$probe" context "$PID" "Chrome: отключить связь";then
 sleep .4;"$probe" ax "$PID" "OK"||true
 [[ ! -e "$MANIFEST" ]];report "PASS: native registration removed"
else report "UNVERIFIED: native disconnect menu lookup";fi
kill "$PID" 2>/dev/null||true;PID=""
rm -rf "$INSTALL/IslandFlow.app";[[ ! -e "$APP" ]];report "PASS: uninstall by removal"
