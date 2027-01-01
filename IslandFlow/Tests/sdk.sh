#!/bin/bash
set -euo pipefail
sw_vers
xcodebuild -version
echo "SDK $(xcrun --show-sdk-version) $(uname -m)"
frameworks="$(xcrun --show-sdk-path)/System/Library/Frameworks"
cd "$frameworks"
ls | grep -Ei 'media|playing|music|activity'
for dir in NowPlaying MediaPlayer MusicKit; do
  swift=$(find -L "$dir.framework/Modules/" -name 'arm64*-apple-macos.swiftinterface' 2>/dev/null | grep -vE 'private|package' | head -1 || true)
  if [[ -n "$swift" ]]; then
    echo "$swift"
    grep -E 'public (final )?(class|actor|struct|protocol|enum|static (var|func|let)) ' "$swift" | grep -Ei 'session|nowplaying|systemmusicplayer|remotecommand|playinginfo' | cut -c1-200 |head -100 || true
  fi
done
grep -iE 'now playing|@property|@interface' MediaPlayer.framework/Headers/MPNowPlayingInfoCenter.h |head -30
test ! -d MediaRemote.framework || echo "Review SDK changes"

