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
TOKEN="$(curl --noproxy '*' -fsS --max-time 2 http://127.0.0.1:8766/ | sed -nE 's/^const LOCAL_TOKEN="([[:xdigit:]]{64})";$/\1/p' | head -n 1)"
[[ "$TOKEN" =~ ^[[:xdigit:]]{64}$ ]] || exit 1
post(){ printf 'header = "X-Home-Flow: %s"\n' "$TOKEN" | curl --config - --noproxy '*' -fsS --max-time 4 -H 'Origin: http://127.0.0.1:8766' -H 'Content-Type: application/json' --data "$2" "http://127.0.0.1:8766/$1"; }
post lab_identity '{}' > "$TMP/id"
post lab_code_identity '{}' > "$TMP/code"
field(){ /usr/bin/plutil -extract "$2" raw -o - "$1"; }
[ "$(field "$TMP/id" bundle_id)" = media.semenov.homeflow ]
[ "$(field "$TMP/id" running_bundle_id)" = media.semenov.homeflow ]
[ "$(field "$TMP/id" bundle_path)" = "$APP" ]
[ "$(field "$TMP/id" appkit_ready)" = true ]
[ "$(field "$TMP/code" self_static.cdhash)" = "$HASH" ]
[ "$(field "$TMP/code" static_identity_matches_disk)" = true ]
[ "$(field "$TMP/code" dynamic_validity)" = 0 ]
[ "$(field "$TMP/code" disk_validity)" = 0 ]
pid="$(field "$TMP/id" pid)"
[[ "$pid" =~ ^[0-9]+$ ]]
listeners="$(lsof -nP -a -p "$pid" -iTCP:8766 -sTCP:LISTEN -t)"
printf '%s\n' "$listeners" | grep -Fx "$pid" >/dev/null
post tool '{"name":"permissions_status","args":{}}' > "$TMP/perms"
# The existing permissionStatus contract puts accessibility and screen first;
# verify IDs before reading state, and never infer unchecked as granted.
[ "$(field "$TMP/perms" items.0.id)" = accessibility ]
[ "$(field "$TMP/perms" items.1.id)" = screen ]
ax="$(field "$TMP/perms" items.0.state)"
screen="$(field "$TMP/perms" items.1.state)"
for state in "$ax" "$screen"; do case "$state" in granted|denied|unchecked|blocked|unconfirmed|unknown) ;; *) exit 1;; esac; done
printf 'accessibility=%s\nscreen_capture=%s\n' "$ax" "$screen"
