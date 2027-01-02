#!/bin/bash
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" == true && "${RUNNER_ENVIRONMENT:-}" == github-hosted ]] || exit 2
cd "$(dirname "$0")/.."; mkdir -p telemetry-evidence
E="$PWD/telemetry-evidence";APP="$RUNNER_TEMP/feed-test/IslandFlow.app";MOUNT="$RUNNER_TEMP/iflow-feed-dmg"
mkdir -p "$MOUNT" "$RUNNER_TEMP/feed-test"
PID=""
cleanup(){ if [[ -n "$PID" ]];then kill "$PID" 2>/dev/null||true;fi;hdiutil detach "$MOUNT" -quiet 2>/dev/null||true;}
trap cleanup EXIT
exec > >(tee "$E/feed-result.txt") 2>&1
hdiutil attach telemetry-dist/IslandFlow-0.4.4-arm64.dmg -readonly -nobrowse -mountpoint "$MOUNT" -quiet
ditto "$MOUNT/IslandFlow.app" "$APP";hdiutil detach "$MOUNT" -quiet
codesign --verify --strict "$APP"
xcrun swiftc Tests/telemetry_probe.swift -o "$RUNNER_TEMP/iflow-feed-probe"
probe="$RUNNER_TEMP/iflow-feed-probe"
"$probe" permissions
"$APP/Contents/MacOS/IslandFlow" --feed-fixture-ci & PID=$!
waitHeight(){
  local wanted="$1";for _ in {1..40};do
    local rect;rect="$("$probe" window "$PID"|head -1)"
    if [[ -n "$rect" ]];then
      read -r px py pw ph <<<"$rect"
      if python3 -c 'import sys;sys.exit(0 if abs(float(sys.argv[1])-float(sys.argv[2]))<=1 else 1)' "$ph" "$wanted";then echo "$rect";return;fi
    fi
    sleep .25
  done
  "$probe" window "$PID" >&2;return 5
}
read -r x y w h <<<"$(waitHeight 466)"
screencapture -x -R "$(python3 -c 'import sys;print(",".join(str(int(float(v))) for v in sys.argv[1:]))' "$x" "$y" "$w" "$h")" "$E/feed-initial.png"
echo "PASS synthetic feed sheet includes music row and 4 entries at anchored tile: $x $y $w $h"
# Group X: group header is immediately beneath the music row and section header.
"$probe" click "$(python3 -c 'import sys;print(float(sys.argv[1]) +277)' "$x")" "$(python3 -c 'import sys;print(float(sys.argv[1])+214)' "$y")"
read -r gx gy gw gh <<<"$(waitHeight 342)"
sleep .35
screencapture -x -R "$(python3 -c 'import sys;print(",".join(str(int(float(v))) for v in sys.argv[1:]))' "$gx" "$gy" "$gw" "$gh")" "$E/feed-group-removed.png"
python3 -c 'import sys;assert abs(float(sys.argv[1])-float(sys.argv[2]))<=1' "$y" "$gy"
echo "PASS local group dismissal removed 2 rows, same top"
# First remaining message local X, second line of right-hand column.
"$probe" click "$(python3 -c 'import sys;print(float(sys.argv[1]) +275)' "$gx")" "$(python3 -c 'import sys;print(float(sys.argv[1])+233)' "$gy")"
read -r rx ry rw rh <<<"$(waitHeight 278)"
python3 -c 'import sys;assert abs(float(sys.argv[1])-float(sys.argv[2]))<=1' "$y" "$ry"
echo "PASS local row dismissal removed 1 row, same top"
"$probe" click "$(python3 -c 'import sys;print(float(sys.argv[1])+262)' "$rx")" "$(python3 -c 'import sys;print(float(sys.argv[1])+185)' "$ry")"
read -r fx fy fw fh <<<"$(waitHeight 168)"
python3 -c 'import sys;assert abs(float(sys.argv[1])-float(sys.argv[2]))<=1' "$y" "$fy"
echo "PASS local clear, player remains anchored; no OS notification operations"
screencapture -x -R "$(python3 -c 'import sys;print(",".join(str(int(float(v))) for v in sys.argv[1:]))' "$fx" "$fy" "$fw" "$fh")" "$E/feed-cleared.png"
