#!/usr/bin/env python3
"""Native thermal attribution: bounded KCP aggregate deltas on existing writer tick."""
from pathlib import Path
import hashlib
import sys
TARGET = "olc/olc-vp8channel/src/lane.rs"
BASE_SHA = "97f1071d9c06b626185ab10f0e6aa9109edd0675fe5d86c11f89f6e82dae5a5b"
HELPER = """// Existing KCP counters, sampled on the existing writer clock only.
// These are generated/received KCP segments, not physical network bytes.
const HEALTH_SAMPLE_NS: i64 = 60_000_000_000;

#[derive(Debug, Default, Clone, Copy, PartialEq, Eq)]
struct HealthCounts {
    out: u64,
    input: u64,
    retrans: u64,
    repeat: u64,
    dropped: u64,
}

impl HealthCounts {
    fn delta(self, previous: Self) -> Option<Self> {
        Some(Self {
            out: self.out.checked_sub(previous.out)?,
            input: self.input.checked_sub(previous.input)?,
            retrans: self.retrans.checked_sub(previous.retrans)?,
            repeat: self.repeat.checked_sub(previous.repeat)?,
            dropped: self.dropped.checked_sub(previous.dropped)?,
        })
    }
}

#[derive(Debug, Default)]
struct HealthSample(Option<(i64, HealthCounts)>);

impl HealthSample {
    fn observe(&mut self, now: i64, read: impl FnOnce() -> HealthCounts)
        -> Option<(i64, HealthCounts)>
    {
        if let Some((at, previous)) = self.0 {
            let elapsed = now.saturating_sub(at);
            if elapsed < HEALTH_SAMPLE_NS { return None; }
            let current = read();
            self.0 = Some((now, current));
            let delta = current.delta(previous)?;
            if delta == HealthCounts::default() { return None; }
            return Some((elapsed / 1_000_000, delta));
        }
        self.0 = Some((now, read()));
        None
    }
}

"""
TEST = """    #[test]
    fn pixel3623_health_samples_are_bounded_and_reset_safe() {
        let mut s = HealthSample::default();
        let initial = HealthCounts { out: 10, input: 20, retrans: 1, repeat: 2, dropped: 0 };
        assert_eq!(s.observe(0, || initial), None);
        for i in 1..60_000 {
            assert_eq!(s.observe(i * 1_000_000, || panic!("not due")), None);
        }
        let later = HealthCounts { out: 110, input: 220, retrans: 5, repeat: 6, dropped: 3 };
        assert_eq!(s.observe(HEALTH_SAMPLE_NS, || later), Some((60_000,
            HealthCounts { out: 100, input: 200, retrans: 4, repeat: 4, dropped: 3 })));
        assert_eq!(s.observe(2 * HEALTH_SAMPLE_NS, || later), None);
        assert_eq!(s.observe(3 * HEALTH_SAMPLE_NS, || initial), None);
        s = HealthSample::default();
        assert_eq!(s.observe(4 * HEALTH_SAMPLE_NS, || later), None);
    }

"""
def apply(root):
    p = Path(root) / TARGET
    raw = p.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == BASE_SHA, "not exact shipped effective 324 lane.rs"
    s = raw.decode()
    edits = [
        ("/// \u0060dataLane\u0060.\n#[derive(Debug, Default)]", HELPER + "/// \u0060dataLane\u0060.\n#[derive(Debug, Default)]"),
        ("    seen: Option<u64>,\n    push_since:", "    seen: Option<u64>,\n    health: HealthSample,\n    push_since:"),
        ("            self.seen = id;\n            self.push_since = 0;", "            self.seen = id;\n            self.health = HealthSample::default();\n            self.push_since = 0;"),
        ("                let (share, verdict) = self.frames.judge(&mut rt.delivery, p.full_packets());", """                if let Some((elapsed_ms, d)) = self.health.observe(now, || {
                    let k = rt.sess.kcp().counters();
                    HealthCounts {
                        out: k.out_segs, input: k.in_segs, retrans: k.retrans_segs,
                        repeat: k.repeat_segs, dropped: rt.sess.stats().output_dropped,
                    }
                }) {
                    info!("vp8channel: KCP interval_ms={} out_segments={} in_segments={} retrans_segments={} repeat_segments={} output_dropped={}",
                        elapsed_ms, d.out, d.input, d.retrans, d.repeat, d.dropped);
                }
                let (share, verdict) = self.frames.judge(&mut rt.delivery, p.full_packets());"""),
        ("mod tests {\n", "mod tests {\n" + TEST),
    ]
    for old,new in edits:
        assert s.count(old) == 1, old[:80]
        s = s.replace(old,new,1)
    p.write_text(s)
    print("OBHODUS_3623_EXACT_BASE_SOURCE PASS")
if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.flags.optimize:
        raise SystemExit("use exact reconstructed shipped source, assertions required")
    apply(sys.argv[1])
