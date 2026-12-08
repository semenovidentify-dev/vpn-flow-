#!/bin/bash
# Real install/rollback fixture on an isolated GitHub macOS runner ONLY.
set -euo pipefail
umask 077
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
HERE="$(cd "$(dirname "$0")" && pwd)"
[ "${GITHUB_ACTIONS:-}" = true ] && [ "${RUNNER_ENVIRONMENT:-}" = github-hosted ] || { echo "Hosted CI only"; exit 1; }
[ "$(uname -s)" = Darwin ] && [ "$(uname -m)" = arm64 ]
[ "$#" = 1 ]
P="$1"
case "$P" in "$RUNNER_TEMP"/Home-Flow-CI-*) ;; *) exit 1;; esac
APP="$HOME/Applications/Home Flow.app"
STATE="$HOME/Library/Application Support/Home Flow"
UI="$STATE/UI"
# Never exercise a migration over an existing user's application or state.
[ ! -e "$APP" ] && [ ! -L "$APP" ] && [ ! -e "$STATE" ] && [ ! -L "$STATE" ]
[ ! -e "/Applications/Home Flow.app" ]
if pgrep -u "$(id -u)" -x HomeFlow >/dev/null || lsof -nP -iTCP:8766 -sTCP:LISTEN >/dev/null 2>&1; then
 echo "Pre-existing Home Flow or port owner; refusing fixture"; exit 1
fi
cleanup(){
 if [ -d "$APP" ] && [ "$(/usr/libexec/PlistBuddy -c 'Print CFBundleIdentifier' "$APP/Contents/Info.plist" 2>/dev/null || true)" = media.semenov.homeflow ]; then
  pkill -u "$(id -u)" -x HomeFlow 2>/dev/null || true
 fi
}
trap cleanup EXIT
hash(){ codesign -dv --verbose=4 "$1" 2>&1 | sed -n 's/^CDHash=//p'; }
refresh_manifest(){
 local dir="$1" file
 (
  cd "$dir"
  # Preserve exact known manifest entries. New fixture resource is sealed
  # and explicitly appended, never collect arbitrary user files.
  cp Package.sha256 Manifest.old
  : > Package.sha256
  while IFS= read -r line; do
   file="${line#*  }"
   [ -f "$file" ] && [ ! -L "$file" ]
   shasum -a 256 "$file" >> Package.sha256
  done < Manifest.old
  rm Manifest.old
  if [ -f "Home Flow.host-bundle/Contents/Resources/ci-fixture.txt" ]; then
   shasum -a 256 "Home Flow.host-bundle/Contents/Resources/ci-fixture.txt" >> Package.sha256
  fi
  shasum -a 256 -c Package.sha256
 )
}
check_running(){
 local expected="$1"
 [ "$(hash "$APP")" = "$expected" ]
 [ ! -e "$STATE/install.lock" ]
 [ ! -e "$STATE/PermissionRepair" ]
 /bin/bash "$P/Permission Snapshot.command"
}
ALT="$RUNNER_TEMP/fixture-prior-homeflow"
ditto "$P" "$ALT"
printf 'CI predecessor fixture\n' > "$ALT/Home Flow.host-bundle/Contents/Resources/ci-fixture.txt"
printf '\n<!-- CI predecessor UI fixture -->\n' >> "$ALT/Voice UI.html"
/usr/bin/codesign --force --sign - --timestamp=none "$ALT/Home Flow.host-bundle"
refresh_manifest "$ALT"
oldhash="$(hash "$ALT/Home Flow.host-bundle")"
newhash="$(hash "$P/Home Flow.host-bundle")"
[ -n "$oldhash" ] && [ -n "$newhash" ] && [ "$oldhash" != "$newhash" ]
/bin/bash "$ALT/Install Home Flow.command" --install
check_running "$oldhash"
cmp "$ALT/Voice UI.html" "$UI/index.html"
printf 'preserve-fixture\n' > "$STATE/ci-state"
# Check the live predecessor without stopping it or modifying state.
prior_pid="$(pgrep -u "$(id -u)" -x HomeFlow)"
[ -n "$prior_pid" ]
cp "$STATE/last-install-status.txt" "$RUNNER_TEMP/fixture-status-before"
 /bin/bash "$P/Install Home Flow.command" --check-update
[ "$(pgrep -u "$(id -u)" -x HomeFlow)" = "$prior_pid" ]
cmp "$STATE/last-install-status.txt" "$RUNNER_TEMP/fixture-status-before"
cmp "$ALT/Voice UI.html" "$UI/index.html"
[ "$(hash "$APP")" = "$oldhash" ]
echo "PASS: read-only update preflight left actual prior process, signature and UI unchanged"
# Upgrade a differently sealed but protocol-compatible actual running host.
# The installer snapshots current live permissions and rejects regressions.
 /bin/bash "$P/Install Home Flow.command" --install
check_running "$newhash"
cmp "$P/Voice UI.html" "$UI/index.html"
[ "$(cat "$STATE/ci-state")" = preserve-fixture ]
grep -F 'SUCCESS: V24' "$STATE/last-install-status.txt"
echo "PASS: actual module host upgrade, signed identity and UI bytes confirmed"
# Build a signed executable that exits immediately. Valid package seal,
# deliberately no listening host. Must trigger rollback, not success.
BAD="$RUNNER_TEMP/fixture-unready-homeflow"
ditto "$P" "$BAD"
printf 'int main(void){return 0;}\n' > "$RUNNER_TEMP/fixture-unready.c"
/usr/bin/clang -arch arm64 "$RUNNER_TEMP/fixture-unready.c" -o "$BAD/Home Flow.host-bundle/Contents/MacOS/HomeFlow"
/usr/bin/codesign --force --sign - --timestamp=none "$BAD/Home Flow.host-bundle"
refresh_manifest "$BAD"
/bin/bash "$BAD/Install Home Flow.command" --check
cp "$UI/index.html" "$RUNNER_TEMP/fixture-ui-before"
cp "$UI/index.html.sha256" "$RUNNER_TEMP/fixture-ui-sha-before"
if /bin/bash "$BAD/Install Home Flow.command" --install; then
 echo "Unexpected acceptance of unready signed fixture"; exit 1
fi
check_running "$newhash"
cmp "$RUNNER_TEMP/fixture-ui-before" "$UI/index.html"
cmp "$RUNNER_TEMP/fixture-ui-sha-before" "$UI/index.html.sha256"
[ "$(cat "$STATE/ci-state")" = preserve-fixture ]
grep -F 'FAILED: V24 не установлена' "$STATE/last-install-status.txt"
echo "PASS: unready signed host refused; exact former host, UI and state restored"
# Exercise actual process restart and tab lifecycle, not synthetic handlers.
pkill -u "$(id -u)" -x HomeFlow 2>/dev/null || true
for i in {1..50}; do pgrep -u "$(id -u)" -x HomeFlow >/dev/null || break; sleep .1; done
if pgrep -u "$(id -u)" -x HomeFlow >/dev/null; then exit 1; fi
python3 "$HERE/test-restart-macos.py"
echo "PASS: hosted installation, rollback, restart and tab lifecycle (no TCC grant or owner Mac test)"
