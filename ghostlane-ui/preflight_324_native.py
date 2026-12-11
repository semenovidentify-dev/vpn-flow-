#!/usr/bin/env python3
"""Opt-in 324 ICE-TCP source gate, after the complete 318 tree."""
from pathlib import Path
import hashlib
import subprocess
import sys
from preflight_318_native import PIN, snapshot

BASE = Path(__file__).resolve().parent
SCRIPT = "pixel3618/prepare_ice_tcp_compaction_lab.py"
MODEL = "pixel3618/model_ice_tcp_compaction.py"
TARGET = "olc/olc-rtc/src/icetcp.rs"
TESTS = (
    "pixel3618_deframer_matches_eager_compaction_across_chunking",
    "pixel3618_partial_frame_uses_tail_and_compacts_when_needed",
)

def manifest():
    entries = [Path(__file__).name, "preflight_318_native.py", SCRIPT, MODEL]
    digest = hashlib.sha256()
    digest.update((PIN + "\n").encode())
    for name in entries:
        digest.update((name + "\0" + hashlib.sha256((BASE / name).read_bytes()).hexdigest() + "\n").encode())
    return digest.hexdigest()

def apply(root):
    assert subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip() == PIN
    channel = (root / "olc/olc-vp8channel/src/channel.rs").read_text()
    assert "mod pixel3612_idle_reservation_tests" in channel, "318 base missing"
    # Retain earlier send-side compaction and stall-clock behavior.
    existing = (
        "pixel355_short_writes_preserve_bytes_without_repeated_compaction",
        "pixel355_partial_buffer_is_released_on_error_or_eof",
        "pixel356_stall_deadline_tracks_live_pending_connections",
    )
    prior = (root / TARGET).read_text()
    for name in existing:
        assert prior.count("fn " + name + "(") == 1, name
    before = snapshot(root)
    subprocess.run([sys.executable, str(BASE / SCRIPT), str(root)], check=True)
    after = snapshot(root)
    changed = {p for p in before.keys() | after.keys() if before.get(p) != after.get(p)}
    assert changed == {TARGET}, changed
    source = (root / TARGET).read_text()
    for name in (*existing, *TESTS):
        assert source.count("fn " + name + "(") == 1, name
    subprocess.run(["git", "-C", str(root), "diff", "--check", "HEAD"], check=True)
    print("OBHODUS_324_NATIVE_SCOPE PASS")

if __name__ == "__main__":
    if sys.flags.optimize:
        raise SystemExit("assertions required")
    if len(sys.argv) != 2:
        raise SystemExit("expected --manifest or prepared core tree")
    if sys.argv[1] != "--manifest":
        apply(Path(sys.argv[1]).resolve())
    print("OBHODUS_324_NATIVE_MANIFEST", manifest())
