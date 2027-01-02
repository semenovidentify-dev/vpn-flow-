#!/bin/bash
set -euo pipefail
[[ "$GITHUB_ACTIONS" == true && "$RUNNER_ENVIRONMENT" == github-hosted ]] || exit 2
cd "$(dirname "$0")/.."
MOUNT="$RUNNER_TEMP/iflow-ui";E="$PWD/telemetry-evidence";APP="$RUNNER_TEMP/Applications/IslandFlow.app"
mkdir -p "$MOUNT" "$E" "$RUNNER_TEMP/Applications"
exec > >(tee "$E/interaction.txt") 2>&1
hdiutil attach telemetry-dist/IslandFlow-0.3.6-arm64.dmg -readonly -nobrowse -mountpoint "$MOUNT" -quiet
ditto "$MOUNT/IslandFlow.app" "$APP";hdiutil detach "$MOUNT" -quiet
codesign --verify --strict "$APP"
shasum -a 256 "$APP/Contents/MacOS/IslandFlow"
lipo -archs "$APP/Contents/MacOS/IslandFlow";uname -m
sips -s format jpeg -s formatOptions 36 -z 48 48 "$APP/Contents/Resources/AppIcon.icns" --out "$E/test-cover.jpg"
xcrun swiftc Tests/Backdrop.swift -o "$RUNNER_TEMP/backdrop"
xcrun swiftc Tests/telemetry_probe.swift -o "$RUNNER_TEMP/probe";probe="$RUNNER_TEMP/probe"
xcrun swiftc Tests/display_modes.swift -o "$RUNNER_TEMP/mode";mode="$RUNNER_TEMP/mode"
originalMode="$("$mode" get)"
"$mode" 1920 > "$E/mode.txt" 2>&1 & modePID=$!
cleanup(){
 kill "$modePID" 2>/dev/null||true
 "$mode" set "$originalMode" || true
}
trap cleanup EXIT
defaults write media.semenov.islandflow IslandFlow.mediaSource -string chromeYandex
defaults write media.semenov.islandflow Events.mode -string cards
defaults write media.semenov.islandflow Events.apps -dict com.apple.TextEdit TextEdit
defaults write media.semenov.islandflow IslandFlow.activityHidden -bool false
defaults write com.apple.universalaccess reduceMotion -bool false
sleep 4;cat "$E/mode.txt";"$probe" permissions
export E APP probe mode originalMode
python3 -u Tests/interact.py
