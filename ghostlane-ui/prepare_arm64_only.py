#!/usr/bin/env python3
"""Narrow the pinned Android builder to the owner's ARM64 device.

The host UniFFI generator still runs on the CI machine, but it reads the
ARM64 archive; no Android x86_64 or ARMv7 binary is built. Keep upstream
release flags, BoringSSL proof, 16 KiB alignment and API import checks.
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

replace("  for abi in arm64-v8a armeabi-v7a x86_64; do",
        "  for abi in arm64-v8a; do")
replace("  [ -s \"$OUT/report.txt\" ] || return 1",
        """  [ -s "$OUT/report.txt" ] || return 1
  grep -Fxq 'VPNFLOW_ABIS arm64-v8a' "$OUT/report.txt" || return 1
  [ "$(find "$OUT/jniLibs" -mindepth 1 -maxdepth 1 -type d -printf '%f\\n')" = "arm64-v8a" ] || return 1""")
replace("--target aarch64-linux-android --target armv7-linux-androideabi --target x86_64-linux-android",
        "--target aarch64-linux-android")

start = s.index("for quad in aarch64-linux-android:")
end = s.index("  IFS=: read -r target", start)
s = s[:start] + "for quad in aarch64-linux-android:arm64-v8a:aarch64-linux-android:aarch64-linux-android; do\n" + s[end:]

# The ARMv7 clang shim is not needed for ARM64.
start = s.index("  # cc-rs (aws-lc-sys) looks for arm-linux-androideabi-clang")
end = s.index("  # BoringSSL is C++:", start)
s = s[:start] + s[end:]

# Replace the cross-ABI comparison (no other Android ABI exists in this
# build) with an architecture check and a non-empty exported symbol set.
start = s.index("for abi in arm64-v8a armeabi-v7a; do")
end = s.index("# Kotlin bindings:", start)
s = s[:start] + '''"$bin/llvm-readelf" -h "$jni/arm64-v8a/libghostlane_core.so" | grep -E 'Machine:[[:space:]]+AArch64' >/dev/null
test -s "$chk/exports-arm64-v8a.txt"
say "EXPORTS arm64-v8a: $(wc -l < "$chk/exports-arm64-v8a.txt" | tr -d ' ') defined dynamic symbols"
say "VPNFLOW_ABIS arm64-v8a"

''' + s[end:]

replace('target/x86_64-linux-android/release/libghostlane_core.a',
        'target/aarch64-linux-android/release/libghostlane_core.a')
replace('  # Every ABI is built with boring, and an ABI where that fails fails the\n  # build: a library without BoringSSL cannot join VK Calls or MTS Link.',
        '  # Preserve BoringSSL in the ARM64 core.')
p.write_text(s)
