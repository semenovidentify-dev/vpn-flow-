#!/bin/bash
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" == true && "${RUNNER_ENVIRONMENT:-}" == github-hosted ]] || exit 2
cd "$(dirname "$0")/.."; mkdir -p telemetry-evidence
E="$PWD/telemetry-evidence";APP="$PWD/telemetry-dist/IslandFlow.app";PID="";MUSIC=""
cleanup(){ if [[ -n "${modePID:-}" ]];then kill "$modePID" 2>/dev/null||true;fi;if [[ -n "$PID" ]];then kill "$PID" 2>/dev/null||true;fi;if [[ -n "$MUSIC" ]];then kill "$MUSIC" 2>/dev/null||true;fi; }
trap cleanup EXIT
MOUNT="$RUNNER_TEMP/iflow-native";mkdir -p "$MOUNT"
hdiutil attach telemetry-dist/IslandFlow-0.3.7-arm64.dmg -readonly -nobrowse -mountpoint "$MOUNT" -quiet
ditto "$MOUNT/IslandFlow.app" "$APP"
hdiutil detach "$MOUNT" -quiet
codesign --verify --strict "$APP"
xcrun swiftc Tests/telemetry_probe.swift -o "$RUNNER_TEMP/iflow-apple-probe";probe="$RUNNER_TEMP/iflow-apple-probe"
if [[ "${3:-}" == album ]];then
  xcrun swiftc Tests/display_modes.swift -o "$RUNNER_TEMP/iflow-display"
  "$RUNNER_TEMP/iflow-display" 1920 > "$E/mode.txt" 2>&1 & modePID=$!
  defaults write com.apple.universalaccess reduceMotion -bool false
  sleep 4;"$probe" permissions|grep -q "1920.0, 1080.0"
fi
"$probe" permissions|tee "$E/result.txt"
if [[ "$1" == Spotify ]];then
  export HOMEBREW_NO_AUTO_UPDATE=1 HOMEBREW_NO_ANALYTICS=1
  brew install --cask spotify
  codesign --verify --strict --verbose=2 /Applications/Spotify.app
  codesign -dv /Applications/Spotify.app 2>&1 |tee "$E/spotify.txt"
  test "$(defaults read /Applications/Spotify.app/Contents/Info CFBundleIdentifier)" == com.spotify.client
else
  python3 - "$RUNNER_TEMP/Island Flow Demo.wav" <<'PY'
import sys,wave
with wave.open(sys.argv[1],"wb") as w:
 w.setnchannels(1);w.setsampwidth(2);w.setframerate(8000);w.writeframes(b"\0\0"*8000*150)
PY
  if [[ "${3:-}" == album ]];then
    sips -s format jpeg -z 256 256 "$APP/Contents/Resources/AppIcon.icns" --out "$E/cover.jpg"
    xcrun swift Tests/local-music.swift "$RUNNER_TEMP/Island Flow Demo.wav" "$E/cover.jpg" "$RUNNER_TEMP"
  fi
fi
[[ -z "$(pgrep -x "$1" || true)" ]]
open -n "$APP";for _ in {1..30}; do PID="$(pgrep -x IslandFlow|head -1||true)";[[ -n "$PID" ]]&&break;sleep .2;done
sleep 2
[[ -z "$("$probe" window "$PID")" && -z "$(pgrep -x "$1" || true)" ]]
echo "PASS fresh launch, no automatic player" |tee -a "$E/result.txt"
if [[ "$1" == Music ]];then
  choice="Apple Music"
  if [[ "${3:-}" == album ]];then
    if [[ "${4:-}" == queue ]];then
      bash Tests/queue.sh
    elif [[ "${4:-}" == playlist ]];then
      printf '#EXTM3U\n%s\n%s\n' "$RUNNER_TEMP/Island-1.m4a" "$RUNNER_TEMP/Island-2.m4a" > "$RUNNER_TEMP/IslandPlaylist.m3u8"
      open -a Music "$RUNNER_TEMP/IslandPlaylist.m3u8"
    else open -a Music "$RUNNER_TEMP/Island-1.m4a" "$RUNNER_TEMP/Island-2.m4a";fi
  else open -a Music "$RUNNER_TEMP/Island Flow Demo.wav";fi
else
  spctl --assess --type execute --verbose=4 /Applications/Spotify.app
  open /Applications/Spotify.app &
  choice="Spotify"
  sleep 4;screencapture -x "$E/initial-open.png"
  "$probe" spotify-open |tee -a "$E/result.txt" || true
  sleep 4
fi
for _ in {1..30};do MUSIC="$(pgrep -x "$1"|head -1||true)";[[ -n "$MUSIC" ]]&&break;sleep .3;done
[[ -n "$MUSIC" ]]
sleep 5
screencapture -x "$E/player.png"
"$probe" status "$PID";sleep 1
xy="$("$probe" window "$PID"|head -1)";read -r x y w h <<<"$xy"
read -r px py <<<"$(python3 -c 'import sys;x,y=map(float,sys.argv[1:]);print(x+302,y+18)' "$x" "$y")"
"$probe" click "$px" "$py";sleep .4
"$probe" ax "$PID" "$choice";sleep 2
screencapture -x "$E/automation-consent.png"
# Exercise only this test prompt through standard accessibility, in an isolated
# ephemeral macOS login. If protected, record it as unverified. No TCC writes.
if "$probe" consent "$1" "$2" |tee -a "$E/result.txt";then
  sleep 3
  screencapture -x "$E/after.png"
  if [[ "$2" == allow && "$1" == Music && -n "$("$probe" window "$PID")" ]];then
    if [[ "${3:-}" == album ]];then
      screencapture -x -v -V 8 -R 700,0,520,296 "$E/music.mov" >/dev/null 2>&1 & VIDEO=$!
      sleep .95
      "$probe" click 960 52;sleep .7
    else "$probe" status "$PID";sleep .8;fi
    read -r x y w h <<<"$("$probe" window "$PID"|head -1)"
    [[ "$h" == "174.0" ]]
    screencapture -x "$E/before-pause.png"
    if [[ "${3:-}" == album ]];then screencapture -x -R 700,0,520,296 "$E/island.png";fi
    read -r px py <<<"$(python3 -c 'import sys;x,y=map(float,sys.argv[1:]);print(x+251,y+105)' "$x" "$y")"
    if [[ "${3:-}" == album ]];then
      "$probe" drag "$(python3 -c 'import sys;print(float(sys.argv[1])+166)' "$x")" "$(python3 -c 'import sys;print(float(sys.argv[1])+143)' "$y")" "$(python3 -c 'import sys;print(float(sys.argv[1])+292)' "$x")" "$(python3 -c 'import sys;print(float(sys.argv[1])+143)' "$y")"
      sleep 1.8;screencapture -x "$E/seek.png"
    fi
    "$probe" click "$px" "$py";sleep 2;screencapture -x "$E/paused.png"
    "$probe" click "$px" "$py";sleep 2;screencapture -x "$E/resumed.png"
    if [[ "${3:-}" == album ]];then
      xx="$(python3 -c 'import sys;print(float(sys.argv[1])+300)' "$x")"
      "$probe" click "$xx" "$py";sleep 1.4;screencapture -x "$E/next.png"
      xx="$(python3 -c 'import sys;print(float(sys.argv[1])+202)' "$x")"
      # Only use Previous if this exact player actually offers it.
      if [[ "${4:-}" == queue ]];then
        "$probe" click "$xx" "$py";sleep 1.4;screencapture -x "$E/previous.png"
      fi
      wait "$VIDEO";kill "$MUSIC";MUSIC="";sleep 3
      screencapture -x "$E/player-closed.png"
      test -z "$(pgrep -x Music||true)"
      echo "PASS no player relaunch" |tee -a "$E/result.txt"
    fi
  else
    "$probe" status "$PID";sleep .8;screencapture -x "$E/source-state.png"
  fi
else
  echo "UNVERIFIED macOS protected consent flow, no override" |tee -a "$E/result.txt"
fi
