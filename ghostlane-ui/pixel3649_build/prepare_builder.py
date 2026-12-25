#!/usr/bin/env python3
"""Bind only the isolated, proven 349 receive-bound overlay to Android CI."""
from pathlib import Path
import hashlib
import subprocess
import sys

HERE = Path(__file__).resolve().parent
BOUNDS = HERE.parent / "pixel3649_bounds" / "prepare_bounds.py"
EXPECTED = "eccdf44fc3bc7fdaa882f4257086ed0933db9e601bca3438425f25e4df92f82f"
def bounds_manifest():
    result = subprocess.check_output([sys.executable, str(BOUNDS), "--manifest"], text=True).strip()
    assert result == "OBHODUS_349_BOUNDS_MANIFEST " + EXPECTED, result
    return EXPECTED
def manifest():
    return hashlib.sha256((bounds_manifest() + "\n" + hashlib.sha256(Path(__file__).read_bytes()).hexdigest()).encode()).hexdigest()
def one(s, anchor, new):
    assert s.count(anchor) == 1, (anchor, s.count(anchor))
    return s.replace(anchor, new, 1)
def apply(root):
    p = Path(root) / "scripts/build-ghostlane-core-android.sh"
    s = p.read_text()
    anchor = 'rustup toolchain install "$GHOSTLANE_CORE_TOOLCHAIN"'
    install = '''bounds349="$candidate_dir/../pixel3649_bounds/prepare_bounds.py"
test "$(python3 "$bounds349" --manifest)" = "OBHODUS_349_BOUNDS_MANIFEST __BOUNDS_DIGEST__"
python3 "$bounds349" "$src"
git -C "$src" diff --check
'''.replace("__BOUNDS_DIGEST__", bounds_manifest())
    # Preserve the exact order of every shipped 348 native overlay.
    assert s.index('python3 "$dns_fix" "$src"') < s.index(anchor)
    s = one(s, anchor, install + anchor)
    gate = '(cd "$src" && $cargo_ test --locked -p olc-client --lib vp8link::tests) 2>&1 | tee -a "$cargo_log"\n'
    checks = '''for bounds_case in pixel349_future_una_drops_nothing pixel349_future_una_wraps_correctly pixel349_confirmed_control_peer_only pixel349_oversize_prefix_rejoins_once pixel349_oversize_frame_unread pixel349_datagram_batch_capped pixel349_transport_delivers_rejoin_to_provider pixel349_short_record_goes_no_further; do
    grep -Ex "test ([[:alnum:]_]+::)*$bounds_case [.][.][.] ok" "$cargo_log"
done
say "OBHODUS_349_BOUNDS_TESTS PASS BUILD_MANIFEST"
'''.replace("BUILD_MANIFEST", manifest())
    assert s.index('(cd "$src" && $cargo_ test --locked -p olc-kcp)') < s.index(gate)
    assert s.index('(cd "$src" && $cargo_ test --locked -p olc-vp8channel)') < s.index(gate)
    s = one(s, gate, gate + checks)
    p.write_text(s)
if __name__ == "__main__":
    assert len(sys.argv) == 2 and not sys.flags.optimize
    if sys.argv[1] != "--manifest":
        apply(Path(sys.argv[1]).resolve())
    print("OBHODUS_349_BUILD_MANIFEST", manifest())
