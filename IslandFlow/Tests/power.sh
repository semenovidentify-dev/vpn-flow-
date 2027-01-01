#!/bin/bash
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" == true && "${RUNNER_ENVIRONMENT:-}" == github-hosted ]] || exit 2
cd "$(dirname "$0")/.."; mkdir -p telemetry-evidence
E="$PWD/telemetry-evidence";APP="$RUNNER_TEMP/Applications/IslandFlow.app";PID=""
MOUNT="$RUNNER_TEMP/iflow-power";mkdir -p "$MOUNT" "$RUNNER_TEMP/Applications"
cleanup(){ if [[ -n "$PID" ]];then kill "$PID" 2>/dev/null||true;fi;hdiutil detach "$MOUNT" -quiet || true; }
trap cleanup EXIT
exec > >(tee "$E/power.txt") 2>&1
xcrun swiftc Tests/telemetry_probe.swift -o "$RUNNER_TEMP/iflow-probe";probe="$RUNNER_TEMP/iflow-probe"
xcrun swiftc Tests/display-sleep.swift -o "$RUNNER_TEMP/iflow-watcher"
hdiutil attach telemetry-dist/IslandFlow-0.3.4-arm64.dmg -readonly -nobrowse -mountpoint "$MOUNT" -quiet
ditto "$MOUNT/IslandFlow.app" "$APP"
codesign --verify --strict "$APP"
defaults write media.semenov.islandflow IslandFlow.mediaSource -string chromeYandex
B="$HOME/Library/Application Support/IslandFlow"
mkdir -p "$B";[[ ! -e "$B/status.json" ]];echo '{"title":"Stale before launch","kind":"music"}' > "$B/status.json"
sleep 1;open -n "$APP";sleep 2;PID="$(pgrep -x IslandFlow|head -1)"
test -z "$("$probe" window "$PID")";echo "PASS saved bridge file ignored on launch"
SOCK="/tmp/islandflow-chrome-$(id -u)/media.sock"
test -S "$SOCK"
echo '{"title":"New local status","kind":"music"}' > "$B/incoming";mv "$B/incoming" "$B/status.json";sleep 1
test -n "$("$probe" window "$PID")";rm "$B/status.json";sleep 1
test -z "$("$probe" window "$PID")";echo "PASS fresh atomic status displayed and deletion observed"
"$RUNNER_TEMP/iflow-watcher" > "$E/events.txt" & WATCH=$!
sleep 1;pmset displaysleepnow || echo "Runner cannot request virtual display sleep"
sleep 5;if test -S "$SOCK";then during=present;else during=absent;fi;echo "socket during interval: $during"
caffeinate -u -t 3 &
sleep 1;"$probe" move 80 350 || true;sleep 4;cat "$E/events.txt"
if test -S "$SOCK";then echo "socket after wake: present";else echo "socket after wake: absent";fi
kill "$WATCH" || true
if grep -q 'display sleep' "$E/events.txt" && grep -q 'display wake' "$E/events.txt";then
 test "$during" = absent; test -S "$SOCK"; test -z "$("$probe" window "$PID")";echo "PASS received display sleep and wake, empty upon return"
else echo "No verified full display cycle. No system sleep requested.";fi
kill -0 "$PID"
