#!/bin/bash
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" == true && "${RUNNER_ENVIRONMENT:-}" == github-hosted ]] || exit 2
cd "$(dirname "$0")/..";mkdir -p telemetry-evidence
E="$PWD/telemetry-evidence";APP="$PWD/telemetry-dist/IslandFlow.app";PID="";modePID=""
MOUNT="$RUNNER_TEMP/iflow-motion-mount";mkdir -p "$MOUNT"
hdiutil attach telemetry-dist/IslandFlow-0.3.6-arm64.dmg -readonly -nobrowse -mountpoint "$MOUNT" -quiet
ditto "$MOUNT/IslandFlow.app" "$APP"
hdiutil detach "$MOUNT" -quiet
sips -s format jpeg -s formatOptions 33 -z 48 48 "$APP/Contents/Resources/AppIcon.icns" --out "$E/test-cover.jpg"
codesign --verify --strict "$APP"
xcrun swiftc Tests/display_modes.swift -o "$RUNNER_TEMP/iflow-display";mode="$RUNNER_TEMP/iflow-display"
xcrun swiftc Tests/telemetry_probe.swift -o "$RUNNER_TEMP/iflow-probe";probe="$RUNNER_TEMP/iflow-probe"
originalMode="$("$mode" get)";originalReduce="$(defaults read com.apple.universalaccess reduceMotion 2>/dev/null||echo unknown)"
cleanup(){ if [[ -n "$PID" ]];then kill "$PID" 2>/dev/null||true;fi
 if [[ -n "$modePID" ]];then kill "$modePID" 2>/dev/null||true;fi
 "$mode" set "$originalMode" 2>/dev/null||true
 if [[ "$originalReduce" == 1 ]];then defaults write com.apple.universalaccess reduceMotion -bool true||true;elif [[ "$originalReduce" == 0 ]];then defaults write com.apple.universalaccess reduceMotion -bool false||true;else defaults delete com.apple.universalaccess reduceMotion 2>/dev/null||true;fi
 defaults delete media.semenov.islandflow IslandFlow.mediaSource 2>/dev/null||true
 defaults delete media.semenov.islandflow IslandFlow.activityHidden 2>/dev/null||true
}
trap cleanup EXIT
"$mode" 1920 > "$E/mode.txt" 2>&1 & modePID=$!;sleep 4;cat "$E/mode.txt"
"$probe" permissions|tee "$E/display.txt"
"$probe" permissions | grep '1920.0, 1080.0' | grep -q 'display_fps=60'
CENTER=960
defaults write media.semenov.islandflow IslandFlow.mediaSource -string chromeYandex
defaults write media.semenov.islandflow IslandFlow.activityHidden -bool false
for state in false true;do
 defaults write com.apple.universalaccess reduceMotion -bool "$state";sleep .5
 "$probe" permissions|tee -a "$E/result.txt"
 "$probe" permissions|grep -q "reduce_motion=$state"
 open -n "$APP";for _ in {1..30};do PID="$(pgrep -x IslandFlow|head -1||true)";[[ -n "$PID" ]]&&break;sleep .2;done
 sleep 1
 export E APP PID probe CENTER state
 python3 Tests/record-native.py |tee -a "$E/result.txt"
 kill "$PID" 2>/dev/null||true
 for _ in {1..20};do kill -0 "$PID" 2>/dev/null||break;sleep .2;done
 PID=""
done
