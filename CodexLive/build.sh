#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
sdk_ver="$(xcrun --sdk macosx --show-sdk-version)"
major="${sdk_ver%%.*}"
minor="${sdk_ver#*.}"; minor="${minor%%.*}"
if [[ $major -lt 27 || ($major -eq 27 && $minor -lt 3) ]]; then echo "macOS 27.3 SDK required" >&2; exit 2; fi
out="${1:-$PWD/dist}"
mkdir -p "$out"; out="$(cd "$out" && pwd)"
# Xcode build is required for public App Intents metadata extraction.
xcodebuild -project CodexLive.xcodeproj -scheme CodexLive -configuration Release -destination 'generic/platform=macOS' -derivedDataPath "$out/DerivedData" CODE_SIGNING_ALLOWED=NO build
app="$out/Codex Live.app"; ditto "$out/DerivedData/Build/Products/Release/CodexLive.app" "$app"
widget="$app/Contents/PlugIns/CodexQuotaActivity.appex"
test -x "$app/Contents/MacOS/CodexLive"
test -x "$widget/Contents/MacOS/CodexQuotaActivity"
codesign --force --sign - --entitlements Widget.entitlements "$widget"
codesign --force --sign - "$app"
codesign --verify --deep --strict --verbose=2 "$app"
file "$app/Contents/MacOS/CodexLive" "$widget/Contents/MacOS/CodexQuotaActivity"
plutil -lint "$app/Contents/Info.plist" "$widget/Contents/Info.plist"
mkdir -p "$out/staging"; ditto "$app" "$out/staging/Codex Live.app"
ln -sfn /Applications "$out/staging/Applications"
hdiutil create -ov -format UDZO -volname "Island Flow Native - Developer Test" -srcfolder "$out/staging" "$out/IslandFlow-Native-0.2.0-arm64-DEVELOPER-TEST.dmg"
hdiutil verify "$out/IslandFlow-Native-0.2.0-arm64-DEVELOPER-TEST.dmg"
shasum -a 256 "$out/IslandFlow-Native-0.2.0-arm64-DEVELOPER-TEST.dmg" > "$out/SHA256.txt"
