#!/bin/bash
# Read-only Home Flow diagnostic. Never changes permissions, TCC, apps or saved data.
set +x
set -u
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
STATE="$HOME/Library/Application Support/Home Flow"
URL="http://127.0.0.1:8766"
# A double-click retains a private report and copies it for support.
# --no-log/--report remain noninteractive diagnostic modes.
if [ "$#" = 0 ]; then
 REPORTS="$STATE/Diagnostics"
 [ ! -L "$STATE" ] && [ ! -L "$REPORTS" ] || exit 1
 umask 077
 [ "$(uname -s)" = Darwin ] || exit 1
 mkdir -p "$REPORTS" || exit 1
 chmod 700 "$REPORTS" || exit 1
 REPORT="$(mktemp "$REPORTS/report.XXXXXX")" || exit 1
 /bin/bash "$0" --report > "$REPORT" 2>&1
 RC=$?
 cat "$REPORT"
 if [ "$RC" = 0 ] && /usr/bin/pbcopy < "$REPORT"; then
  printf '\nОтчёт скопирован. Файл: %s\n' "$REPORT"
 else
  printf '\nОтчёт сохранён. Файл: %s\n' "$REPORT"
 fi
 exit "$RC"
fi
printf '%s\n' '=== Home Flow: read-only diagnostic ==='
if [ "$(uname -s)" != Darwin ]; then echo "macOS required"; exit 1; fi
sw_vers

printf '\n=== Last installation result ===\n'
STATUS="$STATE/last-install-status.txt"
if [ -f "$STATUS" ] && [ ! -L "$STATUS" ]; then sed -n '1,8p' "$STATUS"; else echo 'No installation result recorded'; fi
printf '\n=== Installation lock ===\n'
LOCK="$STATE/install.lock"
if [ -d "$LOCK" ] && [ ! -L "$LOCK" ]; then
 echo 'Installation active or interrupted; do not remove the lock or backups manually.'
 if [ -f "$LOCK/owner.txt" ] && [ ! -L "$LOCK/owner.txt" ]; then sed -n '1,6p' "$LOCK/owner.txt"; fi
else echo 'No installation lock'; fi

show_app(){
 local app="$1"
 printf '\n--- %s ---\n' "$app"
 if [ ! -d "$app" ] || [ -L "$app" ]; then echo 'Not present'; return; fi
 for field in CFBundleIdentifier CFBundleShortVersionString CFBundleVersion HomeFlowHostProtocol; do
  printf '%s: ' "$field"
  /usr/libexec/PlistBuddy -c "Print $field" "$app/Contents/Info.plist" 2>/dev/null || echo unknown
 done
 codesign --verify --strict --deep "$app" 2>&1 && echo 'Static verification: OK' || echo 'Static verification: FAILED'
 codesign -d --verbose=4 -r- "$app" 2>&1 | grep -E '^(Executable=|Identifier=|Format=|CodeDirectory |CDHash=|Signature=|TeamIdentifier=|designated =>)' || true
}
printf '\n=== Installed copies (both standard locations) ===\n'
show_app "$HOME/Applications/Home Flow.app"
show_app "/Applications/Home Flow.app"

printf '\n=== Running Home Flow processes ===\n'
pids="$(pgrep -x HomeFlow 2>/dev/null || true)"
if [ -z "$pids" ]; then echo 'No HomeFlow process'; else
 while IFS= read -r pid; do
  [ -n "$pid" ] || continue
  ps -p "$pid" -o pid=,ppid=,comm= || true
  /usr/sbin/lsof -nP -a -p "$pid" -d txt -Fn 2>/dev/null | sed -n 's/^n/  executable: /p' | head -n 3
  /usr/sbin/lsof -nP -a -p "$pid" -iTCP -sTCP:LISTEN 2>/dev/null || true
 done <<EOF
$pids
EOF
fi

printf '\n=== Port 8766 listeners (read-only; other apps are left untouched) ===\n'
/usr/sbin/lsof -nP -iTCP:8766 -sTCP:LISTEN 2>/dev/null || echo 'No listener'
printf '\n=== Home Flow UI directory permissions ===\n'
UI="$STATE/UI"
if [ -d "$UI" ] && [ ! -L "$UI" ]; then
 stat -f 'directory mode=%Lp path=%N' "$UI" 2>/dev/null || true
 for name in index.html index.html.sha256; do
  if [ -e "$UI/$name" ] && [ ! -L "$UI/$name" ]; then stat -f 'mode=%Lp size=%z path=%N' "$UI/$name" 2>/dev/null || true; fi
 done
else echo 'UI directory not present'; fi

printf '\n=== Existing Home Flow server (authenticated, read-only) ===\n'
TOKEN="$(curl --noproxy '*' -fsS --max-time 3 "$URL/" 2>/dev/null | sed -nE 's/^const LOCAL_TOKEN="([[:xdigit:]]{64})";$/\1/p' | head -n 1)"
if [[ "$TOKEN" =~ ^[[:xdigit:]]{64}$ ]]; then
 for endpoint in /lab_identity /lab_code_identity /permission_state; do
  printf '%s: ' "$endpoint"
  printf 'header = "X-Home-Flow: %s"\n' "$TOKEN" | curl --config - --noproxy '*' -fsS --max-time 5 -H "Origin: $URL" -H 'Content-Type: application/json' --data '{}' "$URL$endpoint" || echo 'request failed'
  printf '\n'
 done
else echo 'No recognized Home Flow session on 127.0.0.1:8766'; fi
unset TOKEN

printf '\n=== Recent Home Flow startup log ===\n'
if [ -f "$STATE/startup.log" ] && [ ! -L "$STATE/startup.log" ]; then tail -n 30 "$STATE/startup.log"; else echo 'No startup log'; fi

if [ "${1:-}" = --no-log ]; then
 printf '\nNo permissions, settings, app files or saved data were changed.\n'
 exit 0
fi
printf '\n=== Home Flow TCC entries (last 2 hours) ===\n'
/usr/bin/log show --last 2h --info --debug --style compact --predicate 'subsystem == "com.apple.TCC" AND eventMessage CONTAINS[c] "media.semenov.homeflow"' 2>&1 | tail -n 60
printf '\nNo permissions, settings, app files or saved data were changed.\n'

