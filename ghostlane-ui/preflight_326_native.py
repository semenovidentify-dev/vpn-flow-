#!/usr/bin/env python3
"""326: exact effective-324 KCP optimization and health counters."""
from pathlib import Path
import hashlib
import subprocess
import sys
from preflight_318_native import PIN, snapshot
from preflight_324_native import manifest as prior_manifest
from pixel3622.prepare_delivery_scan_gate import apply as scan, TARGET as SCAN
from pixel3623.prepare_kcp_health_sample import apply as health, TARGET as HEALTH

BASE = Path(__file__).resolve().parent
TESTS = {
    SCAN: ("pixel3622_delivery_scan_matches_legacy_with_late_writes_and_wrap",
           "pixel3622_no_eligible_bucket_skips_scan_but_late_push_rearms"),
    HEALTH: ("pixel3623_health_samples_are_bounded_and_reset_safe",),
}

def manifest():
    digest = hashlib.sha256((PIN + "\n" + prior_manifest() + "\n").encode())
    for name in (Path(__file__).name, "pixel3622/prepare_delivery_scan_gate.py",
                 "pixel3623/prepare_kcp_health_sample.py"):
        digest.update((name + "\0" + hashlib.sha256((BASE / name).read_bytes()).hexdigest() + "\n").encode())
    return digest.hexdigest()

def apply(root):
    assert subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip() == PIN
    assert "pixel3618_deframer_matches_eager_compaction_across_chunking" in (root / "olc/olc-rtc/src/icetcp.rs").read_text()
    for fn, target in ((scan, SCAN), (health, HEALTH)):
        before = snapshot(root)
        fn(root)
        after = snapshot(root)
        assert {p for p in before.keys() | after.keys() if before.get(p) != after.get(p)} == {target}
        for name in TESTS[target]:
            assert (root / target).read_text().count("fn " + name + "(") == 1
    subprocess.run(["git", "-C", str(root), "diff", "--check", "HEAD"], check=True)
    print("OBHODUS_326_NATIVE_SCOPE PASS")

if __name__ == "__main__":
    if sys.flags.optimize or len(sys.argv) != 2:
        raise SystemExit("expected --manifest or exact prepared 324 tree, assertions enabled")
    if sys.argv[1] != "--manifest":
        apply(Path(sys.argv[1]).resolve())
    print("OBHODUS_326_NATIVE_MANIFEST", manifest())
