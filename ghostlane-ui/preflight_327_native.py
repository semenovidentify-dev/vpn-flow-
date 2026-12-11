#!/usr/bin/env python3
"""327: verified sender wake gate and runtime-detected ARM CRC32C."""
from pathlib import Path
import hashlib
import subprocess
import sys
from preflight_318_native import PIN, snapshot
from preflight_326_native import manifest as prior_manifest
from pixel3624.prepare_send_wake_gate import apply as wake, TARGET
from pixel3625.prepare_arm_crc32c import apply as crc, SCOPE

BASE = Path(__file__).resolve().parent
TESTS = {
    TARGET: ("pixel3624_blocked_senders_wake_only_when_window_opens_or_lifecycle_changes",),
    "olc/olc-kcp/src/link.rs": ("pixel3625_dispatch_matches_portable_for_packet_sizes",),
    "olc/olc-crc32c-arm/src/lib.rs": ("pixel3625_hardware_matches_castagnoli_reference",),
}

def manifest():
    digest = hashlib.sha256((PIN + "\n" + prior_manifest() + "\n").encode())
    for name in (Path(__file__).name, "pixel3624/prepare_send_wake_gate.py",
                 "pixel3625/prepare_arm_crc32c.py"):
        digest.update((name + "\0" + hashlib.sha256((BASE / name).read_bytes()).hexdigest() + "\n").encode())
    return digest.hexdigest()

def apply(root):
    assert subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip() == PIN
    assert "pixel3622_delivery_scan_matches_legacy_with_late_writes_and_wrap" in (root / "olc/olc-vp8channel/src/frames.rs").read_text()
    assert "pixel3623_health_samples_are_bounded_and_reset_safe" in (root / "olc/olc-vp8channel/src/lane.rs").read_text()
    for fn, scope in ((wake, {TARGET}), (crc, SCOPE)):
        before = snapshot(root)
        fn(root)
        after = snapshot(root)
        assert {p for p in before.keys() | after.keys() if before.get(p) != after.get(p)} == scope
    for target, names in TESTS.items():
        for name in names:
            assert (root / target).read_text().count("fn " + name + "(") == 1
    assert "#![forbid(unsafe_code)]" in (root / "olc/olc-kcp/src/lib.rs").read_text()
    subprocess.run(["git", "-C", str(root), "diff", "--check", "HEAD"], check=True)
    print("OBHODUS_327_NATIVE_SCOPE PASS")

if __name__ == "__main__":
    if sys.flags.optimize or len(sys.argv) != 2:
        raise SystemExit("expected --manifest or exact prepared 326 tree, assertions enabled")
    if sys.argv[1] != "--manifest":
        apply(Path(sys.argv[1]).resolve())
    print("OBHODUS_327_NATIVE_MANIFEST", manifest())
