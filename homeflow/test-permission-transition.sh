#!/bin/bash
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
# Extract only the real pure policy functions from the installer under test.
policy="$(sed -n '/^# BEGIN PERMISSION TRANSITION POLICY$/,/^# END PERMISSION TRANSITION POLICY$/p' "$HERE/repair-install.command")"
[ -n "$policy" ]
eval "$policy"
count=0
expect(){
 local wanted="$1"; shift
 local actual=fail
 if "$@"; then actual=pass; fi
 [ "$actual" = "$wanted" ] || { printf 'FAIL: %s (%s expected %s)\n' "$*" "$actual" "$wanted"; exit 1; }
 count=$((count+1))
}
expect pass permission_snapshot_valid granted granted pass
expect pass permission_snapshot_valid denied denied not_granted
expect fail permission_snapshot_valid granted denied not_granted
expect fail permission_snapshot_valid denied granted pass
expect fail permission_snapshot_valid unknown granted pass
expect fail permission_snapshot_valid denied unchecked not_granted
expect pass permission_transition_allowed denied denied not_granted no
expect pass permission_transition_allowed granted denied pass yes
expect pass permission_transition_allowed denied granted not_granted yes
expect fail permission_transition_allowed granted granted pass no
expect fail permission_transition_allowed granted denied pass no
expect fail permission_transition_allowed denied granted not_granted no
expect fail permission_transition_allowed unknown denied not_granted yes
expect fail permission_transition_allowed denied denied not_granted unknown
expect pass permission_preserved denied denied not_granted denied denied not_granted
expect pass permission_preserved denied denied not_granted granted granted pass
expect pass permission_preserved granted granted pass granted granted pass
expect fail permission_preserved granted granted pass denied granted not_granted
expect fail permission_preserved granted granted pass granted denied pass
expect fail permission_preserved granted denied pass granted denied not_granted
expect fail permission_preserved unknown granted pass granted granted pass
expect fail permission_preserved denied denied not_granted denied unknown not_granted
printf 'PASS %s permission transition policy cases (not real TCC grants)\n' "$count"
