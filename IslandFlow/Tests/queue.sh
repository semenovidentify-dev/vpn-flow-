#!/bin/bash
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" == true && "${RUNNER_ENVIRONMENT:-}" == github-hosted ]] || exit 2
cd "$(dirname "$0")/.."; mkdir -p telemetry-evidence
tmp="$RUNNER_TEMP/PlaylistFixture.app/Contents"; mkdir -p "$tmp/MacOS"
cat > "$tmp/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<plist version="1.0"><dict>
<key>CFBundleExecutable</key><string>PlaylistFixture</string>
<key>CFBundleName</key><string>PlaylistFixture</string>
<key>CFBundleIdentifier</key><string>test.local.playlistfixture</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>LSUIElement</key><true/>
<key>NSAppleEventsUsageDescription</key><string>Create a temporary playlist using only the two local CI test files.</string>
</dict></plist>
PLIST
xcrun swiftc Tests/PlaylistFixture.swift -o "$tmp/MacOS/PlaylistFixture"
codesign --force --sign - "$RUNNER_TEMP/PlaylistFixture.app"
open -a Music "$RUNNER_TEMP/Island-1.m4a" "$RUNNER_TEMP/Island-2.m4a";sleep 4
open -n -W "$RUNNER_TEMP/PlaylistFixture.app" --args hosted-CI-only & task=$!
sleep 2;screencapture -x telemetry-evidence/fixture-consent.png
if ! "$RUNNER_TEMP/iflow-apple-probe" consent Music allow PlaylistFixture;then cat "$RUNNER_TEMP/fixture-log.txt" 2>/dev/null||true;kill "$task" || true;exit 3;fi
wait "$task" || true
cp "$RUNNER_TEMP/fixture-log.txt" telemetry-evidence/fixture.txt
cat telemetry-evidence/fixture.txt
grep -q "2 tracks" telemetry-evidence/fixture.txt
