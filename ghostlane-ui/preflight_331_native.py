"""331 diagnostic overlay only on the effective 330 native source."""
import hashlib
from pathlib import Path
import subprocess
import sys
from preflight_318_native import PIN, snapshot
from preflight_330_native import manifest as prior_manifest

BASE = Path(__file__).resolve().parent
LAB = BASE / "pixel3631"
PREVIOUS = "6f1583d3e9172bfe6254cfa114305a79675f8d15c3d6729815827ce2341c5818"
CHANNEL = "olc/olc-vp8channel/src/channel.rs"
INPUTS = {
    CHANNEL: "6bf9e55455f9448edeb8cd8c193ddbf8d091d387e124c45b8bc87c52b41dc18f",
    "olc/olc-vp8channel/src/transport.rs": "2573b66abab91e3a5a7a428976397121b4e5298a3db3531e5fb9559440059f14",
    "olc/olc-kcp/src/kcp.rs": "090a86aa0b736b3052b239477c8ac8f5ce611333eae551a18abf31ae384333ad",
}
PATCH = LAB / "observe.patch"
TEST = LAB / "observations_test.rs"


def manifest():
    if prior_manifest() != PREVIOUS:
        raise ValueError("Unexpected 330 manifest")
    h = hashlib.sha256((PIN + "\n" + PREVIOUS + "\n").encode())
    for path in (Path(__file__), PATCH, TEST):
        h.update((path.name + "\0" + hashlib.sha256(path.read_bytes()).hexdigest() + "\n").encode())
    return h.hexdigest()


def apply(root):
    git = ["git", "-C", str(root)]
    assert subprocess.check_output(git + ["rev-parse", "HEAD"], text=True).strip() == PIN
    before = snapshot(root)
    for name, digest in INPUTS.items():
        assert before.get(name) == digest, "not effective 330: " + name
    # Compare against the actual delivery functions in tests only.
    old = (root / CHANNEL).read_text()
    reference = old[old.index("    fn idle_lab_quiet_after_writer("):old.index("    // Default off; enabling")]
    reference = reference.replace("idle_lab_quiet_after_writer", "stock_after").replace("idle_lab_quiet", "stock_quiet")
    subprocess.run(git + ["apply", "--check", str(PATCH)], check=True)
    subprocess.run(git + ["apply", str(PATCH)], check=True)
    with (root / CHANNEL).open("a") as out:
        out.write("\n#[cfg(test)]\nimpl Channel {\n" + reference + "}\n")
        out.write(TEST.read_text())
    after = snapshot(root)
    changes = {p for p in before.keys() | after.keys() if before.get(p) != after.get(p)}
    assert changes == set(INPUTS), changes
    subprocess.run(git + ["diff", "--check", "HEAD"], check=True)
    print("OBHODUS_331_NATIVE_SCOPE PASS", len(changes))


if __name__ == "__main__":
    if sys.flags.optimize or len(sys.argv) != 2:
        raise SystemExit("use --manifest or <effective 330 core>, assertions enabled")
    digest = manifest()
    if sys.argv[1] != "--manifest":
        apply(Path(sys.argv[1]).resolve())
    print("OBHODUS_331_NATIVE_MANIFEST", digest)
