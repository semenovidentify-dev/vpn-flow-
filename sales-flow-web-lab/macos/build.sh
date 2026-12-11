#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
ARCH="${1:-arm64}"
case "$ARCH" in arm64|x86_64) ;; *) echo "Unsupported architecture"; exit 1 ;; esac
mkdir -p "dist/$ARCH"
APP="dist/$ARCH/Sales Flow Web Test.app"
mkdir -p "$APP/Contents/MacOS"
swiftc -O -target "$ARCH-apple-macos13.0" -framework AppKit -framework WebKit ProbeCore.swift main.swift -o "$APP/Contents/MacOS/SalesFlowWebTest"
cat > "$APP/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleName</key><string>Sales Flow Web Test</string>
<key>CFBundleDisplayName</key><string>Sales Flow Web Test</string>
<key>CFBundleIdentifier</key><string>media.semenov.salesflow.webtest</string>
<key>CFBundleExecutable</key><string>SalesFlowWebTest</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleShortVersionString</key><string>0.3.0</string>
<key>CFBundleVersion</key><string>3</string>
<key>LSMinimumSystemVersion</key><string>13.0</string>
<key>NSHighResolutionCapable</key><true/>
</dict></plist>
PLIST
plutil -lint "$APP/Contents/Info.plist"
codesign --force --sign - "$APP"
codesign --verify --deep --strict --verbose=2 "$APP"
test "$(lipo -archs "$APP/Contents/MacOS/SalesFlowWebTest")" = "$ARCH"
ditto -c -k --sequesterRsrc --keepParent "$APP" "dist/$ARCH/SalesFlow-WebTest-macOS-$ARCH.zip"
cd "dist/$ARCH"
shasum -a 256 "SalesFlow-WebTest-macOS-$ARCH.zip" > "SalesFlow-WebTest-macOS-$ARCH.zip.sha256"
