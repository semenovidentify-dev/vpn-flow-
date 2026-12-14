#!/usr/bin/env python3
"""Replay the scoped 330 changes only on the complete native 328 delivery."""
from pathlib import Path
import hashlib
import subprocess
import sys
from preflight_318_native import PIN, snapshot
from preflight_328_native import manifest as prior_manifest

BASE = Path(__file__).resolve().parent
LAB = BASE / "pixel3630"
FILES = ("body.patch", "idle.patch", "meter_test.rs", "idle_test.rs", "body_test.rs")
INPUTS = {
    "olc/olc-vp8channel/src/channel.rs": "284f7e266bd223256c358edb0e10f138cbeee631d748583968ae96828011df55",
    "olc/olc-vp8channel/src/frames.rs": "23c1a0faeaaa8d6324ca5fa945f164b234be34e9e7088871e6b3fbaf80b7a4b5",
    "olc/olc-vp8channel/src/lane.rs": "a0bcfca156da5fc6aa98e6e17c69e0382cee1c5a3fed292cfb3c91bc347d80eb",
    "olc/olc-vp8channel/src/transport.rs": "5e233bf004aece62880825cb16d0fe5fa185e9ac5b3b571bb4886370e9102890",
    "olc/olc-client/src/vp8link.rs": "fb27e48471407a4c76007dd48c84c5c4d39b82776066093e4917e88ab86fcc08",
    "olc/olc-kcp/src/kcp.rs": "6b400572e247e154a18bd18d19ca4eb674bee070ca010ee8368c66f7e086edac",
    "olc/olc-kcp/src/session.rs": "03524645f40ee4965631bb5810634648342b602b6612ddcaf9a98e29ff2c1a8a",
}
VP = "olc/olc-vp8channel/src/"


def manifest():
    digest = hashlib.sha256((PIN + "\n" + prior_manifest() + "\n").encode())
    for path in (Path(__file__).resolve(), *(LAB / name for name in FILES)):
        digest.update((path.name + "\0" + hashlib.sha256(path.read_bytes()).hexdigest() + "\n").encode())
    return digest.hexdigest()


def append(path, text):
    with path.open("a") as out:
        out.write(text)


def apply(root, baseline=False):
    git = ["git", "-C", str(root)]
    assert subprocess.check_output(git + ["rev-parse", "HEAD"], text=True).strip() == PIN
    before = snapshot(root)
    for name, expected in INPUTS.items():
        assert before.get(name) == expected, "not native 328: " + name
    assert "pixel3627_ordered_bypass_matches_original" in (root / (VP + "rtp_reader.rs")).read_text()
    channel = root / (VP + "channel.rs")
    transport = root / (VP + "transport.rs")
    if baseline:
        # Only the test can see the retained cap. Do not patch runtime code.
        append(channel, """
#[cfg(test)]
impl Channel {
    pub(crate) fn pixel3630_limit(&self) -> usize { self.writer.data.frames.limit }
}
""")
    else:
        session = root / "olc/olc-kcp/src/session.rs"
        old = session.read_text()
        start = old.index("    pub(crate) fn read_body(")
        end = old.index("    /// Whether [`Session::read`]", start)
        reference = old[start:end].rstrip().replace("pub(crate) fn read_body", "fn reference_body")
        patches = [str(LAB / name) for name in FILES if name.endswith(".patch")]
        subprocess.run(git + ["apply", "--check", *patches], check=True)
        subprocess.run(git + ["apply", *patches], check=True)
        append(session, "\n#[cfg(test)]\nimpl Session {\n" + reference + "\n}\n")
        append(session, (LAB / "body_test.rs").read_text())
        append(channel, (LAB / "meter_test.rs").read_text())
    append(transport, (LAB / "idle_test.rs").read_text())
    after = snapshot(root)
    files = {p for p in before.keys() | after.keys() if before.get(p) != after.get(p)}
    allowed = {VP + "channel.rs", VP + "transport.rs"} if baseline else set(INPUTS)
    assert files == allowed, files ^ allowed
    subprocess.run(git + ["diff", "--check", "HEAD"], check=True)
    print("OBHODUS_330_NATIVE_SCOPE PASS", "baseline" if baseline else "candidate", len(files))


if __name__ == "__main__":
    if sys.flags.optimize or not (len(sys.argv) == 2 or (len(sys.argv) == 3 and sys.argv[1] == "--baseline")):
        raise SystemExit("use --manifest or [--baseline] <prepared 328 core>, assertions enabled")
    if sys.argv[-1] != "--manifest":
        apply(Path(sys.argv[-1]).resolve(), len(sys.argv) == 3)
    print("OBHODUS_330_NATIVE_MANIFEST", manifest())
