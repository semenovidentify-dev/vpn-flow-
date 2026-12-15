"""Offline-only experiment. Never called by Android builds or applied to either input.
Check if periodic requests can block dwell and what the ceiling might be if a
single successful keyframe could preserve quiescence. Not a shipping patch.
"""
import csv
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile

import mixed


def additional(src):
    # The temporary token is never visible to the scheduler. Don't exercise the
    # alternative after a blackout cap, on missing traffic or unresolved work.
    def replace(old, new):
        nonlocal src
        assert src.count(old) == 1, old
        src = src.replace(old, new)

    replace("    after_duplicate: Option<Instant>,", """    after_duplicate: Option<Instant>,
    relay_probe: Option<Instant>,""")
    replace("            after_duplicate: None,", """            after_duplicate: None,
            relay_probe: None,""")
    replace("        self.after_duplicate = None;\n        // A pending", """        self.after_duplicate = None;
        self.relay_probe = None;
        // A pending""")
    replace("    fn interrupt(&mut self, event: Reset) {", """    fn interrupt(&mut self, event: Reset) {
        self.relay_probe = None;""")
    replace("            self.interrupt(Reset::Key);", """            let now = tokio::time::Instant::now().into_std();
            let saved = self.idle_quiet_since.filter(|_| {
                self.idle_gate(now, true).is_none() && self.writer.data.frames.limit == 0 &&
                self.last_peer_frame.is_some_and(|at| now.saturating_duration_since(at) <= Duration::from_secs(1)) &&
                [&self.data, &self.control].iter().all(|p| !p.readable() && p.rt.as_ref().is_some_and(|rt|
                    !rt.delivery.verdict_pending() && rt.sess.kcp().queue_lens() == (0,0,0,0)))
            });
            self.interrupt(Reset::Key);
            self.relay_probe = saved;""")
    replace("        let resume = self.after_duplicate.take().filter", """        let relay = self.relay_probe.take().filter(|_| self.keyframe_wanted &&
            self.idle_gate(now, false).is_none() && self.writer.data.frames.limit == 0);
        let resume = self.after_duplicate.take().filter""")
    replace("struct Dress<'a> {", """struct Dress<'a> {
    key_ok: bool,
    refused: bool,""")
    replace("        let mut sink = Dress {", """        let mut sink = Dress {
            key_ok: false,
            refused: false,""")
    replace("        let accepted = (self.out)(bytes);", """        let accepted = (self.out)(bytes);
        self.key_ok |= keyframe && accepted;
        self.refused |= !accepted;""")
    replace("        if let Some(since) = resume {", """        let relay = relay.filter(|_| sink.key_ok && !sink.refused);
        if let Some(since) = resume.or(relay) {""")
    return src


def suite(src):
    body = mixed.fixture(src)
    # The source regression checks all three replies at the end. In this
    # experiment consume the control replies immediately, as a running reader would.
    body = body.replace("let mut down = 0;", "let mut down = 0; let mut replies = 0;")
    body = body.replace("t.handle_incoming_frame(plain);", """t.handle_incoming_frame(plain);
                    while let Some(pong) = t.with_channel(|c| c.read_control()) {
                        assert_eq!(pong, b"pong");
                        replies += 1;
                    }""")
    start = body.index("            for _ in 0..3 {")
    end = body.index("        }\n        assert_eq!(down, 2);", start)
    body = body[:start] + "            assert_eq!(replies, 3);\n" + body[end:]
    body = body.replace("relay: bool", "relay: u64").replace("if relay && (ms - 12_000) % 1667", "if relay > 0 && (ms - 12_000) % relay")
    body = body.replace("if relay { assert!(keys >= 17); } else { assert_eq!(keys, 15); }",
                        "assert!(keys >= 15);")
    body = body.replace("if plain.len() > EPOCH_HDR_LEN {",
                        "if plain.len() > EPOCH_HDR_LEN || f.len() == vp9::KEYFRAME_SPAN {")
    body = body.replace("if kind == 2 && (ms - 12_000)", "if plain.len() > EPOCH_HDR_LEN && kind == 2 && (ms - 12_000)")
    body = body.replace("for relay in [false, true]", "for relay in [0, 1667, 5000, 10000]")
    return body.replace("assert_eq!(a, b);", "let _ = (a, b);")


def run(root, prototype):
    with tempfile.TemporaryDirectory() as work:
        dest = Path(work) / "copy"
        shutil.copytree(root, dest, ignore=shutil.ignore_patterns(".git", "target"))
        directory = dest / "olc/olc-vp8channel/src"
        transport = directory / "transport.rs"
        module = suite(transport.read_text())
        with transport.open("a") as out:
            out.write(module)
        if prototype:
            channel = directory / "channel.rs"
            channel.write_text(additional(channel.read_text()))
        proc = subprocess.run(["cargo", "+1.96.0", "test", "--release", "--locked", "-p", "olc-vp8channel",
                               "--lib", "--", "--nocapture", "--test-threads=1"],
                              cwd=dest, text=True, stdout=subprocess.PIPE,
                              env=dict(os.environ, CARGO_TARGET_DIR=str(Path(work) / "target")))
        print(proc.stdout, flush=True)
        proc.check_returncode()
        return [s.split("MIX332 ")[1] for s in proc.stdout.splitlines() if "MIX332 " in s]


def compare(ref, probe, output):
    assert len(ref) == len(probe) == 72
    results = []
    for a, b in zip(ref, probe, strict=True):
        x, old = a.split(" slots=")
        y, fresh = b.split(" slots=")
        assert old == fresh, (a, b)
        first = dict(f.split("=") for f in x.split())
        last = dict(f.split("=") for f in y.split())
        for field in first:
            if field not in ("tx", "bytes", "ticks"):
                assert first[field] == last[field], (field, a, b)
        if first["loss"] == "true" or first["relay"] == "0":
            assert a == b
        results.append(dict(**first, probe_tx=last["tx"], probe_bytes=last["bytes"], probe_ticks=last["ticks"]))
    with output.open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(results[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(results)
    print("RELAY_PROBE_332 PASS")


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.flags.optimize:
        raise SystemExit("use <332 core> <new results.csv>, assertions enabled")
    root = Path(sys.argv[1])
    compare(run(root, False), run(root, True), Path(sys.argv[2]))
