#!/bin/bash
# Read-only diagnostic for the existing Home Flow release. No install or reset.
set +x
set -u
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
APP="$HOME/Applications/Home Flow.app"
URL="http://127.0.0.1:8766"
printf '%s\n' '=== Home Flow: read-only audit ==='
if [ "$(uname -s)" != Darwin ]; then echo "macOS required"; exit 1; fi
sw_vers
printf '\n=== Last installation result ===\n'
STATUS="$HOME/Library/Application Support/Home Flow/last-install-status.txt"
if [ -f "$STATUS" ]; then head -n 2 "$STATUS"; else echo 'No installation result recorded'; fi
printf '\n=== Installation lock ===\n'
LOCK="$HOME/Library/Application Support/Home Flow/install.lock"
if [ -d "$LOCK" ] && [ ! -L "$LOCK" ]; then
 echo 'Installation active or interrupted; do not remove the lock or backups manually.'
 if [ -f "$LOCK/owner.txt" ] && [ ! -L "$LOCK/owner.txt" ]; then head -n 4 "$LOCK/owner.txt"; fi
else echo 'No installation lock'; fi
printf '\n=== Installed bundle ===\n'
if [ -d "$APP" ]; then
 for field in CFBundleIdentifier CFBundleShortVersionString CFBundleVersion HomeFlowHostProtocol; do
  printf '%s: ' "$field"
  /usr/libexec/PlistBuddy -c "Print $field" "$APP/Contents/Info.plist" 2>/dev/null || echo "unknown"
 done
 codesign --verify --strict --deep "$APP" 2>&1 && echo "Static verification: OK"
 codesign -d --verbose=4 -r- "$APP" 2>&1 | grep -E '^(Executable=|Identifier=|Format=|CodeDirectory |CDHash=|Signature=|TeamIdentifier=|designated =>)' || true
else echo 'Installed bundle not found'; fi
printf '\n=== Running processes ===\n'
for pid in $(pgrep -x HomeFlow 2>/dev/null || true); do
 ps -p "$pid" -o pid=,ppid=,comm= || true
done
/usr/sbin/lsof -nP -iTCP:8766 -sTCP:LISTEN 2>/dev/null || true
printf '\n=== Existing server: read-only state ===\n'
# Never print the HTML page, Gemini key, or local session token.
TOKEN="$(curl --noproxy '*' -fsS --max-time 3 "$URL/" 2>/dev/null | sed -nE 's/^const LOCAL_TOKEN="([[:xdigit:]]{64})";$/\1/p' | head -n 1)"
if [[ "$TOKEN" =~ ^[[:xdigit:]]{64}$ ]]; then
 for endpoint in /lab_identity /permission_state; do
  printf '%s: ' "$endpoint"
  printf 'header = "X-Home-Flow: %s"\n' "$TOKEN" | curl --config - --noproxy '*' -fsS --max-time 5 -H "Origin: $URL" -H 'Content-Type: application/json' --data '{}' "$URL$endpoint" || echo 'request failed'
  printf '\n'
 done
else echo 'No recognized running Home Flow session'; fi
unset TOKEN
if [ "${1:-}" = --no-log ]; then exit 0; fi
printf '\n=== Home Flow TCC entries (last 2 hours) ===\n'
/usr/bin/log show --last 2h --info --debug --style compact --predicate 'subsystem == "com.apple.TCC" AND (eventMessage CONTAINS[c] "media.semenov.homeflow" OR eventMessage CONTAINS[c] "HomeFlow" OR eventMessage CONTAINS[c] "Home Flow")' 2>&1 | tail -n 80
printf '\nNo permissions, settings, app files or saved data were changed.\n'
