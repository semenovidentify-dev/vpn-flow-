#!/usr/bin/env python3
"""314 source preflight: integrate only wire-identical 3589 and 3590.
The experimental idle cadence (3588) remains excluded. No build here.
"""
import ast
import hashlib
from pathlib import Path
import subprocess
import sys

if sys.flags.optimize:
    raise SystemExit("314 preflight requires Python assertions")
base = Path(__file__).resolve().parent
steps = ("pixel3589/prepare_epoch_energy.py", "pixel3590/prepare_recent_ssrc.py")
allowed = {
    "olc/olc-vp8channel/src/channel.rs",
    "olc/olc-vp8channel/src/wire.rs",
    "olc/olc-mtslink/src/readers.rs",
}
tests = {
    "pixel3589_cached_broadcast_tracks_epoch_restart_and_confirmation": "olc/olc-vp8channel/src/channel.rs",
    "pixel3589_direct_header_crc_matches_original_on_all_bit_flips": "olc/olc-vp8channel/src/channel.rs",
    "pixel3590_recent_reader_hint_preserves_lru_and_exact_gauge": "olc/olc-mtslink/src/readers.rs",
}

def manifest():
    entries = [(name, hashlib.sha256((base / name).read_bytes()).hexdigest())
               for name in (Path(__file__).name, *steps)]
    digest = hashlib.sha256("".join(name + "\0" + sha + "\n" for name, sha in entries).encode()).hexdigest()
    return digest, entries

digest, entries = manifest()
if sys.argv[1:] == ["--manifest"]:
    print("OBHODUS_314_MANIFEST native", digest)
    for name, sha in entries:
        print(sha, name)
    raise SystemExit(0)
if sys.argv[1:] == ["--native-test-names"]:
    print("\n".join(tests))
    raise SystemExit(0)
if len(sys.argv) != 3 or sys.argv[1] != "native":
    raise SystemExit("Expected native <prepared-313-tree>")
root = Path(sys.argv[2]).resolve()

def snap():
    names = subprocess.check_output(
        ["git", "-C", str(root), "ls-files", "-z", "--cached", "--others", "--exclude-standard"]
    ).decode().split("\0")
    return {name: hashlib.sha256((root / name).read_bytes()).digest()
            for name in set(names) if name and (root / name).is_file()}

writer = (root / "olc/olc-vp8channel/src/writer.rs").read_text()
assert "KEEPALIVE_IDLE: i64 = 100_000_000" in writer
assert "FORCE_KEEPALIVE: i64 = 2_000_000_000" in writer
assert "relaxed_keepalive_every" not in writer
assert "pixel3577_nonpayload_frames_do_not_wake_plane_readers" in (root / "olc/olc-vp8channel/src/transport.rs").read_text()
assert "pixel3510_held_gauge_matches_full_scan_after_every_packet" in (root / "olc/olc-mtslink/src/readers.rs").read_text()
before = snap()
for name in steps:
    ast.parse((base / name).read_text(), filename=name)
    subprocess.run([sys.executable, str(base / name), str(root)], check=True)
after = snap()
changed = {p for p in before.keys() | after.keys() if before.get(p) != after.get(p)}
assert changed == allowed, (sorted(changed), sorted(allowed))
assert (root / "olc/olc-vp8channel/src/writer.rs").read_text() == writer
for name, path in tests.items():
    assert (root / path).read_text().count("fn " + name + "(") == 1, name
subprocess.run(["git", "-C", str(root), "diff", "--check"], check=True)
print("OBHODUS_314_SOURCE_PREFLIGHT PASS", digest)
