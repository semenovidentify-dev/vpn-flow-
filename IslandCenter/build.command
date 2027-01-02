#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
export CLANG_MODULE_CACHE_PATH="$tmp/ModuleCache"
mkdir -p "$CLANG_MODULE_CACHE_PATH"
xcrun swiftc -swift-version 5 -D TESTING -parse-as-library Sources/Alignment.swift Sources/QuotaReader.swift Sources/InstanceGate.swift Tests/Tests.swift -o "$tmp/check"
cp Tests/quota.py "$tmp/quota"
chmod 700 "$tmp/quota"
"$tmp/check" "$tmp/quota"
APP="$tmp/Island Center.app"
mkdir -p "$APP/Contents/MacOS"
mkdir -p "$APP/Contents/Resources" "$tmp/AppIcon.iconset"
xcrun swiftc Tests/Icon.swift -o "$tmp/icon"
"$tmp/icon" "$tmp/AppIcon.iconset" "$APP/Contents/Resources/AppIcon.icns"
cp Info.plist "$APP/Contents/Info.plist"
xcrun swiftc -target arm64-apple-macos27.3 -swift-version 5 -parse-as-library -O -whole-module-optimization Sources/*.swift -o "$APP/Contents/MacOS/IslandCenter"
codesign --force -s - "$APP"
codesign --verify --strict "$APP"
out="$PWD/Build-$(date +%Y%m%d-%H%M%S)"
mkdir "$out"
ditto -c -k --keepParent "$APP" "$out/IslandCenter-1.11-arm64.zip"
ditto "$APP" "$out/Island Center.app"
echo "Готово. $out"
if [ -z "${CI:-}" ]; then open "$out/Island Center.app"; fi

