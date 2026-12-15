"""332 quiet ACK overlay only on the effective 331 native source."""
import hashlib
from pathlib import Path
import subprocess
import sys
from preflight_318_native import PIN, snapshot
from preflight_331_native import manifest as prior_manifest

BASE = Path(__file__).resolve().parent
LAB = BASE / "pixel3632"
PREVIOUS = "fc2c7de07c6dcf53070f8665972f0113e7ec83ecdc60b3c94e702a17e7807a1e"
CHANNEL = "olc/olc-vp8channel/src/channel.rs"
INPUTS = {CHANNEL: "a5de021ad2ad8b6d56cc721275a3de5d6b3db2fd5278e30651e74fde9719180d"}
PATCH = LAB / "quiet.patch"
TEST = LAB / "tests.rs"


def manifest():
    if prior_manifest() != PREVIOUS:
        raise ValueError("Unexpected 331 manifest")
    h = hashlib.sha256((PIN + "\n" + PREVIOUS + "\n").encode())
    for path in (Path(__file__), PATCH, TEST):
        h.update((path.name + "\0" + hashlib.sha256(path.read_bytes()).hexdigest() + "\n").encode())
    return h.hexdigest()


def apply(root):
    git = ["git", "-C", str(root)]
    assert subprocess.check_output(git + ["rev-parse", "HEAD"], text=True).strip() == PIN
    before = snapshot(root)
    for name, digest in INPUTS.items():
        assert before.get(name) == digest, "not effective 331: " + name
    subprocess.run(git + ["apply", "--check", str(PATCH)], check=True)
    subprocess.run(git + ["apply", str(PATCH)], check=True)
    with (root / CHANNEL).open("a") as out:
        out.write(TEST.read_text())
    after = snapshot(root)
    changes = {p for p in before.keys() | after.keys() if before.get(p) != after.get(p)}
    assert changes == set(INPUTS), changes
    subprocess.run(git + ["diff", "--check", "HEAD"], check=True)
    print("OBHODUS_332_NATIVE_SCOPE PASS", len(changes))


if __name__ == "__main__":
    if sys.flags.optimize or len(sys.argv) != 2:
        raise SystemExit("use --manifest or <effective 331 core>, assertions enabled")
    digest = manifest()
    if sys.argv[1] != "--manifest":
        apply(Path(sys.argv[1]).resolve())
    print("OBHODUS_332_NATIVE_MANIFEST", digest)
