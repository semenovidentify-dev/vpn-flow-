#!/bin/bash
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" == true && "${RUNNER_ENVIRONMENT:-}" == github-hosted ]] || exit 2
cd "$(dirname "$0")/.."; mkdir -p telemetry-evidence
E="$PWD/telemetry-evidence";APP="$RUNNER_TEMP/Applications/IslandFlow.app";PID=""
MOUNT="$RUNNER_TEMP/iflow-compat";mkdir -p "$MOUNT" "$RUNNER_TEMP/Applications"
cleanup(){ if [[ -n "$PID" ]];then kill "$PID" 2>/dev/null||true;fi;hdiutil detach "$MOUNT" -quiet || true; }
trap cleanup EXIT
exec > >(tee "$E/compat.txt") 2>&1
bash Tests/sdk.sh
xcrun swiftc Tests/telemetry_probe.swift -o "$RUNNER_TEMP/iflow-probe";probe="$RUNNER_TEMP/iflow-probe"
"$probe" permissions
hdiutil attach telemetry-dist/IslandFlow-0.3.7-arm64.dmg -readonly -nobrowse -mountpoint "$MOUNT" -quiet
test "$(readlink "$MOUNT/Applications")" = /Applications
open "$MOUNT";sleep 4;screencapture -x "$E/installer.png"
ditto "$MOUNT/IslandFlow.app" "$APP"
ditto -x -k telemetry-dist/IslandFlow-0.3.7-arm64.zip "$RUNNER_TEMP/zip"
cmp "$APP/Contents/MacOS/IslandFlow" "$RUNNER_TEMP/zip/IslandFlow.app/Contents/MacOS/IslandFlow"
shasum -a 256 "$APP/Contents/MacOS/IslandFlow"
codesign --verify --strict --verbose=2 "$APP"
codesign -dv --verbose=3 "$APP"
codesign --verify --strict "$RUNNER_TEMP/zip/IslandFlow.app"
spctl --assess --type execute --verbose=4 "$APP" || echo "Gatekeeper exit $?"
open -n "$APP";sleep 2;PID="$(pgrep -x IslandFlow|head -1)"
test -z "$("$probe" window "$PID")"
open -n "$APP";sleep 2;test "$(pgrep -x IslandFlow)" = "$PID"
test -z "$(pgrep -x Music||true)"
screencapture -x "$E/idle.png"
if ! "$probe" status "$PID";then "$probe" extras "$PID" || true;fi
sleep 1;"$probe" window "$PID"
screencapture -x "$E/gui.png";test -n "$("$probe" window "$PID")"
echo "PASS fresh exact binary, identical ZIP executable, single instance, menu"

