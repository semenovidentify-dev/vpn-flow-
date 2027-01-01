#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
rm -rf dist/IslandFlow.app dist/dmg-stage
mkdir -p dist/IslandFlow.app/Contents/MacOS dist/IslandFlow.app/Contents/Resources
cp -R ChromeExtension dist/IslandFlow.app/Contents/Resources/
APP="dist/IslandFlow.app"
mkdir -p dist/AppIcon.iconset
xcrun swift Tests/Icon.swift dist/AppIcon.iconset
iconutil -c icns dist/AppIcon.iconset -o "$APP/Contents/Resources/AppIcon.icns"
xcrun --sdk macosx swiftc -O -parse-as-library -target arm64-apple-macos14.0 -framework AppKit -framework SwiftUI -framework Security -framework QuartzCore -framework Carbon Sources/*.swift -o "$APP/Contents/MacOS/IslandFlow"
cat > "$APP/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleIconFile</key><string>AppIcon</string>
<key>CFBundleExecutable</key><string>IslandFlow</string>
<key>CFBundleIdentifier</key><string>media.semenov.islandflow</string>
<key>CFBundleName</key><string>Island Flow</string>
<key>CFBundleDisplayName</key><string>Island Flow</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleVersion</key><string>11</string>
<key>CFBundleShortVersionString</key><string>0.3.6</string>
<key>LSMinimumSystemVersion</key><string>14.0</string>
<key>NSAppleEventsUsageDescription</key><string>Island Flow получает текущий трек и управляет выбранным музыкальным приложением только с вашего разрешения.</string>
<key>LSUIElement</key><true/>
<key>NSHighResolutionCapable</key><true/>
</dict></plist>
PLIST
plutil -lint "$APP/Contents/Info.plist"
codesign --force --sign - "$APP"
codesign --verify --strict --verbose=2 "$APP"
file "$APP/Contents/MacOS/IslandFlow"
lipo "$APP/Contents/MacOS/IslandFlow" -verify_arch arm64
if [ "$(uname -m)" = "arm64" ]; then "$APP/Contents/MacOS/IslandFlow" --self-test; else echo "ARM64 execution required on runner" >&2; exit 1; fi
ditto -c -k --sequesterRsrc --keepParent "$APP" dist/IslandFlow-0.3.6-arm64.zip
shasum -a 256 dist/IslandFlow-0.3.6-arm64.zip
# User-facing disk image, with familiar drag-to-Applications path.
mkdir -p dist/dmg-stage
ditto "$APP" dist/dmg-stage/IslandFlow.app
ln -sfn /Applications dist/dmg-stage/Applications
cp Guide.html "dist/dmg-stage/Установка.html"
hdiutil create -quiet -volname 'Island Flow' -srcfolder dist/dmg-stage -format UDZO -ov dist/IslandFlow-0.3.6-arm64.dmg
hdiutil verify dist/IslandFlow-0.3.6-arm64.dmg
shasum -a 256 dist/IslandFlow-0.3.6-arm64.dmg
