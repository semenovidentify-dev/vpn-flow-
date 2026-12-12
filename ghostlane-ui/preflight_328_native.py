#!/usr/bin/env python3
"""328: validated RTP duplicate reuse and ordered fast path."""
from pathlib import Path
import hashlib
import subprocess
import sys
from preflight_318_native import PIN, snapshot
from preflight_327_native import manifest as prior_manifest
from pixel3626.prepare_rtp_duplicate_reuse import apply as reuse, TARGET
from pixel3627.prepare_rtp_ordered_bypass import apply as ordered

BASE = Path(__file__).resolve().parent
TESTS = (
    "pixel3626_replacement_reuses_held_buffer_and_keeps_latest_packet",
    "pixel3626_reorder_matches_original_across_duplicate_gap_and_wrap",
    "pixel3627_ordered_bypass_matches_original_and_never_grows_queue",
)

def manifest():
    digest = hashlib.sha256((PIN + "\n" + prior_manifest() + "\n").encode())
    for name in (Path(__file__).name, "pixel3626/prepare_rtp_duplicate_reuse.py",
                 "pixel3627/prepare_rtp_ordered_bypass.py"):
        digest.update((name + "\0" + hashlib.sha256((BASE / name).read_bytes()).hexdigest() + "\n").encode())
    return digest.hexdigest()

def apply(root):
    assert subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip() == PIN
    assert "pixel3624_blocked_senders_wake_only_when_window_opens_or_lifecycle_changes" in (root / "olc/olc-vp8channel/src/transport.rs").read_text()
    assert "pixel3625_dispatch_matches_portable_for_packet_sizes" in (root / "olc/olc-kcp/src/link.rs").read_text()
    for fn in (reuse, ordered):
        before = snapshot(root)
        fn(root)
        after = snapshot(root)
        assert {p for p in before.keys() | after.keys() if before.get(p) != after.get(p)} == {TARGET}
    source = (root / TARGET).read_text()
    for name in TESTS:
        assert source.count("fn " + name + "(") == 1
    subprocess.run(["git", "-C", str(root), "diff", "--check", "HEAD"], check=True)
    print("OBHODUS_328_NATIVE_SCOPE PASS")

if __name__ == "__main__":
    if sys.flags.optimize or len(sys.argv) != 2:
        raise SystemExit("expected --manifest or exact prepared 327 tree, assertions enabled")
    if sys.argv[1] != "--manifest":
        apply(Path(sys.argv[1]).resolve())
    print("OBHODUS_328_NATIVE_MANIFEST", manifest())
