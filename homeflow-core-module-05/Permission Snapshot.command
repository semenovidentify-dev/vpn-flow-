#!/bin/bash
# Read-only snapshot for an actual running Home Flow. No permission prompts.
# Output deliberately contains only states, not tokens, paths, or raw TCC logs.
set -euo pipefail
umask 077
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
APP="$HOME/Applications/Home Flow.app"
[ "$(uname -s)" = Darwin ] || exit 1
[ -d "$APP" ] && [ ! -L "$APP" ] || exit 1
codesign --verify --deep --strict "$APP" 2>/dev/null || exit 1
HASH="$(codesign -dv --verbose=4 "$APP" 2>&1 | sed -n 's/^CDHash=//p')"
[[ "$HASH" =~ ^[0-9a-fA-F]+$ ]] || exit 1
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
TOKEN="$(curl -q --noproxy '*' -fsS --max-time 2 http://127.0.0.1:8766/ | sed -nE 's/^const LOCAL_TOKEN="([[:xdigit:]]{64})";$/\1/p')"
[[ "$TOKEN" =~ ^[[:xdigit:]]{64}$ ]] || exit 1
post(){ printf 'header = "X-Home-Flow: %s"\n' "$TOKEN" | curl -q --config - --noproxy '*' -fsS --max-time 4 -H 'Origin: http://127.0.0.1:8766' -H 'Content-Type: application/json' --data "$2" "http://127.0.0.1:8766/$1"; }
field(){ /usr/bin/plutil -extract "$2" raw -o - "$1"; }
# Bind the permission observation to the same live host on both sides.
# Explicit returns matter because callers use command substitution.
check_identity(){
 local pid listeners
 post lab_identity '{}' > "$TMP/id" || return 1
 post lab_code_identity '{}' > "$TMP/code" || return 1
 [ "$(field "$TMP/id" host_protocol)" = 24.1 ] || return 1
 [ "$(field "$TMP/id" bundle_id)" = media.semenov.homeflow ] || return 1
 [ "$(field "$TMP/id" running_bundle_id)" = media.semenov.homeflow ] || return 1
 [ "$(field "$TMP/id" bundle_path)" = "$APP" ] || return 1
 [ "$(field "$TMP/id" appkit_ready)" = true ] || return 1
 [ "$(field "$TMP/code" self_static.cdhash)" = "$HASH" ] || return 1
 [ "$(field "$TMP/code" static_identity_matches_disk)" = true ] || return 1
 [ "$(field "$TMP/code" dynamic_validity)" = 0 ] || return 1
 [ "$(field "$TMP/code" disk_validity)" = 0 ] || return 1
 pid="$(field "$TMP/id" pid)" || return 1
 [[ "$pid" =~ ^[1-9][0-9]*$ ]] || return 1
 listeners="$(lsof -nP -a -p "$pid" -iTCP:8766 -sTCP:LISTEN -t)" || return 1
 printf '%s\n' "$listeners" | grep -Fx "$pid" >/dev/null || return 1
 printf '%s\n' "$pid"
}
pid_before="$(check_identity)" || exit 1
# The direct endpoint exists on the exact CI36 baseline. No dependency on
# array order or on the tool dispatcher. No prompts or Apple Events.
post permission_state '{}' > "$TMP/perms"
[ "$(field "$TMP/perms" ok)" = true ]
ax="$(field "$TMP/perms" ax)"
screen="$(field "$TMP/perms" screen)"
# Missing or ambiguous baseline must never be treated as a denial.
for state in "$ax" "$screen"; do
 case "$state" in granted|denied) ;; *) echo "Permission baseline unavailable" >&2; exit 1;; esac
done
probe=not_granted
if [ "$ax" = granted ]; then
 # Read-only IPC on the live host. No prompt, Apple Event or content.
 post lab_ax_probe '{}' > "$TMP/probe" || { echo "Finder AX probe unavailable" >&2; exit 1; }
 [ "$(field "$TMP/probe" ok)" = true ] &&
 [ "$(field "$TMP/probe" status)" = pass ] &&
 [ "$(field "$TMP/probe" trust_before)" = true ] &&
 [ "$(field "$TMP/probe" trust_after)" = true ] &&
 [ "$(field "$TMP/probe" attempted)" = true ] &&
 [ "$(field "$TMP/probe" ax_code)" = 0 ] || { echo "AX trust reported but real Finder IPC not confirmed" >&2; exit 1; }
 probe=pass
fi
post permission_state '{}' > "$TMP/perms-after"
[ "$(field "$TMP/perms-after" ok)" = true ] &&
[ "$(field "$TMP/perms-after" ax)" = "$ax" ] &&
[ "$(field "$TMP/perms-after" screen)" = "$screen" ] || { echo "Permissions changed during observation" >&2; exit 1; }
pid_after="$(check_identity)" || exit 1
[ "$pid_before" = "$pid_after" ] || exit 1
[ -d "$APP" ] && [ ! -L "$APP" ] || exit 1
codesign --verify --deep --strict "$APP" 2>/dev/null || exit 1
[ "$(codesign -dv --verbose=4 "$APP" 2>&1 | sed -n 's/^CDHash=//p')" = "$HASH" ] || exit 1
printf 'accessibility=%s\nscreen_capture=%s\naccessibility_probe=%s\n' "$ax" "$screen" "$probe"
