#!/usr/bin/env bash
# Run in the workflow's pinned Ghostlane checkout before the release build.
set -euo pipefail
patch="$(cd "$(dirname "$0")" && pwd)/hev-mapdns-udp.patch"
src=androidApp/src/main/jni/hev-socks5-tunnel/src/hev-socks5-session-udp.c
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
# Make a missing family assignment visible on hosts that zero fresh stack pages.
# Only the host-test compile for this translation unit uses the pattern.
cat > "$work/host-cc" <<'CC'
#!/bin/sh
for arg in "$@"; do
    case "$arg" in *hev-socks5-session-udp.c) exec gcc -ftrivial-auto-var-init=pattern "$@";; esac
done
exec gcc "$@"
CC
chmod +x "$work/host-cc"
# hev assigns CC inside its Makefile. A make command-line variable overrides it.
export MAKEFLAGS="CC=$work/host-cc"
export CC="$work/host-cc"
git apply --check "$patch"
git apply --include='scripts/android-hev-restart/harness.c' "$patch"
if bash scripts/test-android-hev-restart.sh mapped-udp > "$work/before.log" 2>&1; then
    cat "$work/before.log"; exit 1
fi
cat "$work/before.log"
grep -F 'no matching UDP reply on app port 41003' "$work/before.log"
git apply --include="$src" "$patch"
bash scripts/test-android-hev-restart.sh mapped-udp
