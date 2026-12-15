"""Combine real duplicate frames, repeated keyframe requests and control phases.
Only instruments a disposable test copy of the real two-ended 330 fixture.
"""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def fixture(src):
    start = src.index("mod pixel3630 {")
    end = src.index("    #[tokio::test", start)
    body = src[start:end].replace("mod pixel3630 {", "#[cfg(test)]\nmod mixed332 {")

    def replace(token, extra):
        nonlocal body
        assert body.count(token) == 1, token
        body = body.replace(token, extra)

    replace("phase: Option<u64>", "phase: Option<u64>, kind: u8, relay: bool")
    replace("let mut resumed = None;", """let mut resumed = None;
        let mut old_ack = None;
        let mut old_push = None;
        let mut down = 0;
        let mut replayed = 0;
        let mut outbound = Vec::new();
        let mut responses = Vec::new();
        let mut down_ms = u64::MAX;""")
    replace("if ms == 12_000 {", """if ms == 9_000 { r.send(b"once", now()).unwrap(); }
            if ms == 42_003 { r.send(b"new", now()).unwrap(); }
            if ms == 12_000 {
                assert!(old_ack.is_some() && old_push.is_some() && down == 1);""")
    replace("if let Some(offset) = phase {", """if relay && (ms - 12_000) % 1667 == 311 {
                    t.request_keyframe();
                }
                if kind != 0 && (ms - 12_000) % 3000 == 1512 {
                    let old: &Vec<u8> = if kind == 1 {
                        old_ack.as_ref().unwrap()
                    } else { old_push.as_ref().unwrap() };
                    assert!(matches!(t.handle_incoming_frame(old), crate::channel::Inbound::Data));
                    replayed += 1;
                }
                if let Some(offset) = phase {""")
    replace("frames += 1;", """frames += 1;
                    if plain.len() > EPOCH_HDR_LEN {
                        // Only lengths and offsets, no application data in output.
                        outbound.push((ms, plain.len()));
                        if kind == 2 && (ms - 12_000) % 3000 >= 1512 && (ms - 12_000) % 3000 <= 1532 {
                            responses.push(ms - 12_000);
                        }
                    }""")
    replace("t.handle_incoming_frame(vp9::undress(f).unwrap());", """let plain = vp9::undress(f).unwrap();
                    if ms < 12_000 && plain.len() > EPOCH_HDR_LEN {
                        crate::wire::split_kcp_payload(&plain[EPOCH_HDR_LEN..], |packet| {
                            let part = olc_kcp::link::unwrap(packet).unwrap();
                            let cmd = part[crate::segment::CMD_OFF];
                            if cmd == crate::segment::CMD_ACK && old_ack.is_none() {
                                old_ack = Some(plain.to_vec());
                            } else if cmd == crate::segment::CMD_PUSH && old_push.is_none() {
                                old_push = Some(plain.to_vec());
                            }
                        });
                    }
                    t.handle_incoming_frame(plain);
                    while let Some(data) = t.with_channel(|c| c.read_data()) {
                        if down == 0 { assert_eq!(data, b"once"); }
                        else {
                            assert_eq!(data, b"new");
                            down_ms = ms - 42_003;
                            assert!(down_ms <= 20);
                        }
                        down += 1;
                    }""")
    replace("assert_eq!(keys, 15);", """assert_eq!(down, 2);
        assert_eq!(replayed, if kind == 0 { 0 } else { 10 });
        if kind == 2 { assert_eq!(responses.len(), 10); }
        if relay { assert!(keys >= 17); } else { assert_eq!(keys, 15); }
        println!("MIX332 loss={loss} phase={phase:?} kind={kind} relay={relay} ticks={ticks} tx={frames} bytes={bytes} forced={keys} down_ms={down_ms} udp_ms={} slots={outbound:?}", resumed.unwrap());""")
    return "\n" + body + """
    #[tokio::test(start_paused = true)]
    async fn compare() {
        for phase in [None, Some(0), Some(5000)] {
            for relay in [false, true] {
                for kind in 0..=2 {
                    let a = case(false, phase, kind, relay).await;
                    let b = case(true, phase, kind, relay).await;
                    assert_eq!(a, b);
                }
            }
        }
    }
}
"""


def run(root):
    with tempfile.TemporaryDirectory() as work:
        dest = Path(work) / "copy"
        shutil.copytree(root, dest, ignore=shutil.ignore_patterns(".git", "target"))
        file = dest / "olc/olc-vp8channel/src/transport.rs"
        source = file.read_text()
        file.write_text(source + fixture(source))
        proc = subprocess.run(["cargo", "+1.96.0", "test", "--release", "--locked", "-p", "olc-vp8channel",
                               "--lib", "mixed332::compare", "--", "--nocapture", "--test-threads=1"],
                              cwd=dest, text=True, stdout=subprocess.PIPE,
                              env=dict(os.environ, CARGO_TARGET_DIR=str(Path(work) / "target")))
        print(proc.stdout, flush=True)
        proc.check_returncode()
        return [s.split("MIX332 ")[1] for s in proc.stdout.splitlines() if "MIX332 " in s]


def compare(ref, new):
    assert len(ref) == len(new) == 36
    for a, b in zip(ref, new, strict=True):
        x, old = a.split(" slots=")
        y, fresh = b.split(" slots=")
        assert old == fresh, (a, b)
        first = dict(f.split("=") for f in x.split())
        last = dict(f.split("=") for f in y.split())
        for field in first:
            if field not in ("tx", "bytes", "ticks"):
                assert first[field] == last[field], (field, a, b)
        if first["kind"] == "0":
            assert a == b
        if first["loss"] == "false":
            print("PAIR332", first["phase"], first["relay"], first["kind"], first["tx"], last["tx"],
                  first["ticks"], last["ticks"], first["bytes"], last["bytes"])
    print("MIXED_332 PASS")


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.flags.optimize:
        raise SystemExit("use <331 core> <332 core>, assertions enabled")
    compare(run(Path(sys.argv[1])), run(Path(sys.argv[2])))
