#!/usr/bin/env python3
"""Prepare the pinned upstream Android builder for one explicitly approved patch.

The source pin, release flags and ABI checks remain upstream's. This script
does not apply the native patch until the builder has verified the core pin.
"""
from pathlib import Path
import sys

p = Path(sys.argv[1]) / "scripts/build-ghostlane-core-android.sh"
s = p.read_text()

def replace(old, new):
    global s
    if s.count(old) != 1:
        raise SystemExit("Unexpected pinned builder anchor: " + old[:80])
    s = s.replace(old, new, 1)

replace('kept() {\n', '''# The candidate is a separate build identity, never a stock-core cache hit.
: "${VPNFLOW_NATIVE_PATCH:?missing approved candidate patch}"
patch_sha="$(sha256sum "$VPNFLOW_NATIVE_PATCH" | cut -d ' ' -f 1)"
stamp="$stamp vpnflow-patch $patch_sha"
kept() {
''')
replace('test "$(git -C "$src" rev-parse HEAD)" = "$GHOSTLANE_CORE_COMMIT"\n',
'''test "$(git -C "$src" rev-parse HEAD)" = "$GHOSTLANE_CORE_COMMIT"
test "$GHOSTLANE_CORE_COMMIT" = "b51b37cbe3cb19332cae0e3a7e1c57b81fa19546"
git -C "$src" diff --quiet
git -C "$src" apply --check "$VPNFLOW_NATIVE_PATCH"
git -C "$src" apply "$VPNFLOW_NATIVE_PATCH"
test "$(git -C "$src" diff --name-only)" = "olc/olc-vp8channel/src/writer.rs"
git -C "$src" diff --check
''')
replace('say "PIN $GHOSTLANE_CORE_COMMIT ($profile, Rust $GHOSTLANE_CORE_TOOLCHAIN, NDK $ANDROID_NDK_VERSION, API $api, features: boring)"\n',
'''say "PIN $GHOSTLANE_CORE_COMMIT ($profile, Rust $GHOSTLANE_CORE_TOOLCHAIN, NDK $ANDROID_NDK_VERSION, API $api, features: boring)"
say "VPNFLOW_PATCH_SHA256 $patch_sha"
# Fail closed: the candidate cannot be compiled for Android if its crate tests fail.
(cd "$src" && $cargo_ test --locked -p olc-vp8channel) 2>&1 | tee -a "$cargo_log"
say "VPNFLOW_VP8_TESTS PASS"
''')
p.write_text(s)
