#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
APP="${1:-./Sales Flow.app}"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
CGO_ENABLED=0 GOOS=darwin GOARCH=arm64 go build -trimpath -ldflags='-s -w' -o "$APP/Contents/MacOS/SalesFlow" .
cp Info.plist "$APP/Contents/Info.plist"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
swift ci/icon.swift "$tmp/icon.png"
mkdir "$tmp/AppIcon.iconset"
for size in 16 32 128 256 512; do
  sips -z "$size" "$size" "$tmp/icon.png" --out "$tmp/AppIcon.iconset/icon_${size}x${size}.png" >/dev/null
  sips -z "$((size*2))" "$((size*2))" "$tmp/icon.png" --out "$tmp/AppIcon.iconset/icon_${size}x${size}@2x.png" >/dev/null
done
iconutil -c icns "$tmp/AppIcon.iconset" -o "$APP/Contents/Resources/AppIcon.icns"
