#!/usr/bin/env python3
"""Bind the proven DNS source fix and six fixtures to the 339+ native builder.

Call AFTER prepare_native_candidate.py, BEFORE native compilation/cache restore.
Use --manifest in the CI native cache key and report gate.
"""
from pathlib import Path
import hashlib
import sys

HERE = Path(__file__).resolve().parent
PATCH = HERE / "prepare_partial_family.py"
TESTS = HERE / "partial_family_tests.rs"
FILES = (Path(__file__), PATCH, TESTS)

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def manifest():
    return hashlib.sha256("".join(f"{p.name}\0{digest(p)}\n" for p in FILES).encode()).hexdigest()

def apply(root):
    p = Path(root) / "scripts/build-ghostlane-core-android.sh"
    s = p.read_text()
    anchor = '''python3 -c 'import json,sys; sys.stdout.write(json.load(open(sys.argv[1])))' "$patch339" | git -C "$src" apply -
'''
    assert s.count(anchor) == 1, "339 backport anchor missing"
    install = '''dns_fix="$candidate_dir/../pixel3643_dns/prepare_partial_family.py"
dns_tests="$candidate_dir/../pixel3643_dns/partial_family_tests.rs"
test "$(sha256sum "$dns_fix" | cut -d ' ' -f 1)" = "PATCH_HASH"
test "$(sha256sum "$dns_tests" | cut -d ' ' -f 1)" = "TEST_HASH"
python3 "$dns_fix" "$src"
cat "$dns_tests" >> "$src/olc/olc-net/src/resolver.rs"
git -C "$src" diff --check
'''.replace("PATCH_HASH", digest(PATCH)).replace("TEST_HASH", digest(TESTS))
    s = s.replace(anchor, anchor + install, 1)
    gate = '(cd "$src" && $cargo_ test --locked -p olc-net --lib) 2>&1 | tee -a "$cargo_log"\n'
    assert s.count(gate) == 1, "existing full olc-net lib gate missing"
    checks = '''for dns_case in pixel342_a_survives_silent_aaaa pixel342_aaaa_survives_silent_a pixel342_full_ipv4_first pixel342_empty_is_not_success pixel342_silence_stays_bounded pixel342_cancellation_no_detached_queries; do
    grep -Ex "test ([[:alnum:]_]+::)*$dns_case [.][.][.] ok" "$cargo_log"
done
say "OBHODUS_DNS_PARTIAL_FAMILY_TESTS PASS DNS_MANIFEST"
'''.replace("DNS_MANIFEST", manifest())
    s = s.replace(gate, gate + checks, 1)
    assert s.index('python3 "$dns_fix" "$src"') < s.index(gate)
    p.write_text(s)

if __name__ == "__main__":
    assert len(sys.argv) == 2 and not sys.flags.optimize
    if sys.argv[1] != "--manifest":
        apply(Path(sys.argv[1]).resolve())
    print("OBHODUS_DNS_MANIFEST", manifest())
