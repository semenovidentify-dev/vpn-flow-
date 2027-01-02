#!/bin/bash
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" == true && "${RUNNER_ENVIRONMENT:-}" == github-hosted ]] || exit 2
cd "$(dirname "$0")/.."
mkdir -p visual-evidence
E="$PWD/visual-evidence"; PID=""; FIXTURE=""; CAPTURE=""; BACKDROP="";MOUNT="$RUNNER_TEMP/iflow-visual-mount"
mkdir -p "$MOUNT"
cleanup(){
  if [[ -n "$CAPTURE" ]];then kill "$CAPTURE" 2>/dev/null||true;fi
  if [[ -n "$BACKDROP" ]];then kill "$BACKDROP" 2>/dev/null||true;fi
  if [[ -n "$FIXTURE" ]];then kill "$FIXTURE" 2>/dev/null||true;fi
  if [[ -n "$PID" ]];then kill "$PID" 2>/dev/null||true;fi
  hdiutil detach "$MOUNT" -quiet 2>/dev/null||true
  defaults delete media.semenov.islandflow IslandFlow.mediaSource 2>/dev/null||true
  defaults delete media.semenov.islandflow IslandFlow.hoverExpansion 2>/dev/null||true
  defaults delete media.semenov.islandflow IslandFlow.activityHidden 2>/dev/null||true
}
trap cleanup EXIT
xcrun swiftc Tests/telemetry_probe.swift -o "$RUNNER_TEMP/morph-probe"
xcrun swiftc -parse-as-library Tests/visual-record.swift -framework ScreenCaptureKit -framework AVFoundation -framework CoreMedia -framework CoreGraphics -framework CoreVideo -o "$RUNNER_TEMP/morph-recorder"
xcrun swiftc -parse-as-library Tests/visual-backdrop.swift -framework AppKit -o "$RUNNER_TEMP/morph-backdrop"
probe="$RUNNER_TEMP/morph-probe"
echo "Fresh hosted synthetic desktop accessibility state:"
"$probe" permissions |tee "$E/permissions-before.txt"
# These are disposable runner settings, never changed on the owner's Mac.
# If macOS does not honour the preferences, the recording explicitly remains
# an accessibility fallback; no claim about clear optical refraction.
defaults write com.apple.universalaccess reduceTransparency -bool false || true
defaults write com.apple.universalaccess reduceMotion -bool false || true
sleep .5
"$probe" permissions |tee "$E/permissions-capture.txt"
read -r center cropX <<<"$(python3 - "$E/permissions-capture.txt" <<'PY'
import re,sys
s=open(sys.argv[1]).read()
m=re.search(r'screen_points=\([^,]+,[^,]+, ([\d.]+),',s)
assert m
center=int(float(m.group(1))/2)
print(center,center-210)
PY
)"
defaults write media.semenov.islandflow IslandFlow.mediaSource -string chromeYandex
defaults write media.semenov.islandflow IslandFlow.hoverExpansion -bool true
defaults write media.semenov.islandflow IslandFlow.activityHidden -bool false
run_one(){
 local label="$1" dmg="$2" mode="$3" app="$RUNNER_TEMP/morph-$1/IslandFlow.app" movie="$E/$1.mov"
 shift 3
 mkdir -p "$(dirname "$app")"
 hdiutil attach "$dmg" -readonly -nobrowse -mountpoint "$MOUNT" -quiet
 ditto "$MOUNT/IslandFlow.app" "$app";hdiutil detach "$MOUNT" -quiet
 codesign --verify --strict "$app"
 sips -s format jpeg -s formatOptions 28 -z 48 48 "$app/Contents/Resources/AppIcon.icns" --out "$E/art-$label.jpg" >/dev/null
 "$probe" move 15 400
 "$RUNNER_TEMP/morph-backdrop" "$mode" > "$E/$label-backdrop.txt" 2>&1 & BACKDROP=$!
 for _ in {1..30};do grep -q BACKDROP_READY "$E/$label-backdrop.txt" && break;sleep .15;done
 grep -q BACKDROP_READY "$E/$label-backdrop.txt"
 "$app/Contents/MacOS/IslandFlow" --motion-metrics-ci "$@" > "$E/$label-cadence.txt" 2>&1 & PID=$!
 python3 Tests/visual-media-fixture.py "$E/art-$label.jpg" & FIXTURE=$!
 for _ in {1..50};do
   if "$probe" window "$PID"|awk '{if($4>=16 && $4<=36)found=1} END{exit !found}';then break;fi
   sleep .15
 done
 "$probe" window "$PID" |tee "$E/$label-initial-geometry.txt" |awk '{if($4>=16 && $4<=36)found=1} END{exit !found}'
 "$RUNNER_TEMP/morph-recorder" "$movie" "$cropX" 0 420 252 6.5 > "$E/$label-capture.txt" 2>&1 & CAPTURE=$!
 for _ in {1..60};do
   if grep -q SCREEN_CAPTURE_STARTED "$E/$label-capture.txt";then break;fi
   if ! kill -0 "$CAPTURE" 2>/dev/null;then cat "$E/$label-capture.txt";return 4;fi
   sleep .15
 done
 grep -q SCREEN_CAPTURE_STARTED "$E/$label-capture.txt"
 sleep .45
 "$probe" move "$center" 12;sleep 1.15
 "$probe" window "$PID"|tee "$E/$label-open-geometry.txt"|awk '{if($4>=150 && $4<=172)found=1} END{exit !found}'
 screencapture -x -R "$cropX,0,420,252" "$E/$label-open.png"
 "$probe" move "$center" 125;sleep .45
 "$probe" move 15 400;sleep .95
 "$probe" window "$PID"|tee "$E/$label-closed-geometry.txt"|awk '{if($4>36)bad=1; if($4>=16 && $4<=36)found=1} END{exit bad||!found}'
 "$probe" move "$center" 12;sleep .95
 "$probe" move 15 400
 wait "$CAPTURE";CAPTURE=""
 cat "$E/$label-capture.txt"
 test -s "$movie"
 kill "$FIXTURE" 2>/dev/null||true;wait "$FIXTURE" 2>/dev/null||true;FIXTURE=""
 kill "$PID" 2>/dev/null||true;wait "$PID" 2>/dev/null||true;PID=""
 kill "$BACKDROP" 2>/dev/null||true;wait "$BACKDROP" 2>/dev/null||true;BACKDROP=""
 sleep .4
 echo "PASS recorded actual two-window transition for $label, stationary open/close at same strip, no browser or audio content"
}
previous="$PWD/baseline-dist/IslandFlow-0.4.4-arm64.dmg"
final="$PWD/telemetry-dist/IslandFlow-0.4.4-arm64.dmg"
run_one previous-clear-dark "$previous" dark
run_one final-clear-bright "$final" bright
run_one final-clear-dark "$final" dark
run_one final-regular-bright "$final" bright --glass-regular-ci
run_one final-regular-dark "$final" dark --glass-regular-ci
run_one final-clear-dark-white "$final" dark --glass-light-foreground-ci
run_one final-matched-clear-dark "$final" dark --glass-matched-ci
mkdir -p "$RUNNER_TEMP/Applications" telemetry-evidence
ditto "$RUNNER_TEMP/morph-final-clear-dark/IslandFlow.app" "$RUNNER_TEMP/Applications/IslandFlow.app"
bash Tests/banner-fixture.sh | tee "$E/banner-fixture.txt"
echo "Actual cropped hosted optical comparisons complete. Physical Apple Silicon/optical appearance must not be inferred if Reduce Transparency remains active."
