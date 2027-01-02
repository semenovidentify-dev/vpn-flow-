#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
out="${1:-$PWD/dist}"; mkdir -p "$out"; out="$(cd "$out" && pwd)"
app="$out/Center Test.app"; mkdir -p "$app/Contents/MacOS"
cp Info.plist "$app/Contents/Info.plist"
for arch in arm64 x86_64; do
  xcrun swiftc -swift-version 5 -parse-as-library -O -target "$arch-apple-macos15.0" -framework Security -framework ApplicationServices CenterTest.swift LayoutRead.swift -o "$out/center-$arch"
done
lipo -create "$out/center-arm64" "$out/center-x86_64" -output "$app/Contents/MacOS/CenterTest"
codesign --force --sign - "$app"
codesign --verify --strict --verbose=2 "$app"
"$app/Contents/MacOS/CenterTest" --self-test
mkdir -p "$out/staging"; ditto "$app" "$out/staging/Center Test.app"
ln -sfn /Applications "$out/staging/Applications"
hdiutil create -ov -format UDZO -volname "Center Test" -srcfolder "$out/staging" "$out/Center-Test-0.1.0-universal.dmg"
hdiutil verify "$out/Center-Test-0.1.0-universal.dmg"
shasum -a 256 "$out/Center-Test-0.1.0-universal.dmg" > "$out/SHA256.txt"
