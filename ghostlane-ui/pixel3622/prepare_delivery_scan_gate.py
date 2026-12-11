#!/usr/bin/env python3
"""326 replacement candidate: avoid empty delivery-bucket scans on exact shipped native 324."""
from pathlib import Path
import hashlib
import sys
TARGET = "olc/olc-vp8channel/src/frames.rs"
BASE_SHA = "07cf5f237c824defef11b08f135bf43681c3c6d44f70a91f8cadaf9c1a35968c"
EDITS = [
    ("    newest_ack: i64,\n}", "    newest_ack: i64,\n    // A newer ACK or a late write can make an old bucket eligible.\n    // Otherwise a previous take already cleared every eligible bucket.\n    needs_take: bool,\n}"),
    ("            self.newest_ack = id;\n", "            self.newest_ack = id;\n            self.needs_take = true;\n"),
    ("        b.frames += frames;\n        id", "        b.frames += frames;\n        // A late push can recreate a bucket that take already cleared.\n        if id < self.newest_ack {\n            self.needs_take = true;\n        }\n        id"),
    ("        if before == 0 {\n            return (0, 0, 0);\n        }\n        let (mut pushes", "        if before == 0 || !self.needs_take {\n            return (0, 0, 0);\n        }\n        self.needs_take = false;\n        let (mut pushes"),
]
ANCHOR = "    #[test]\n    fn delivery_track_judges_a_bucket_once_a_later_one_is_answered() {"
TEST = """    // Keep the old scan as an independent reference. The candidate's
    // extra flag is not consulted by this function.
    fn legacy_take(track: &mut DeliveryTrack, from: i64) -> (i64, i64, i64) {
        let before = track.newest_ack;
        if before == 0 { return (0, 0, 0); }
        let (mut pushes, mut acks, mut frames) = (0, 0, 0);
        for b in &mut track.buckets {
            if b.id == 0 || b.id >= before { continue; }
            if b.id >= from {
                pushes += b.pushes;
                acks += b.acks;
                frames += b.frames;
            }
            *b = DeliveryBucket::default();
        }
        (pushes, acks, frames)
    }

    #[test]
    fn pixel3622_delivery_scan_matches_legacy_with_late_writes_and_wrap() {
        for origin in [0u32, 10_000, u32::MAX - 300] {
            let mut candidate = DeliveryTrack::default();
            let mut reference = DeliveryTrack::default();
            let mut seed = 0x3622u32;
            for step in 0..50_000u32 {
                seed = seed.wrapping_mul(1664525).wrapping_add(1013904223);
                let ts = origin.wrapping_add(step * 17)
                    .wrapping_sub((seed >> 8) % 12_000);
                let (p,a,f) = match seed & 7 {
                    0..=3 => (1,0,0),
                    4..=5 => (0,1,0),
                    6 => (0,0,1),
                    _ => (0,0,0),
                };
                assert_eq!(candidate.count(ts,p,a,f), reference.count(ts,p,a,f));
                if step % 3 == 0 || seed & 16 != 0 {
                    let from = if seed & 32 == 0 { 0 } else {
                        reference.newest_ack - i64::from(seed % 64)
                    };
                    assert_eq!(candidate.take(from), legacy_take(&mut reference, from));
                    // A second take with any threshold must find nothing.
                    assert_eq!(candidate.take(i64::MIN), legacy_take(&mut reference, i64::MIN));
                    assert_eq!(candidate.newest_ack, reference.newest_ack);
                    for (a,b) in candidate.buckets.iter().zip(reference.buckets.iter()) {
                        assert_eq!((a.id,a.pushes,a.acks,a.frames),(b.id,b.pushes,b.acks,b.frames));
                    }
                }
            }
        }
    }

    #[test]
    fn pixel3622_no_eligible_bucket_skips_scan_but_late_push_rearms() {
        let mut t = DeliveryTrack::default();
        t.count(1000, 1, 0, 0);
        t.count(1000, 0, 1, 0);
        assert!(t.needs_take);
        assert_eq!(t.take(0), (0,0,0));
        for _ in 0..1000 {
            t.count(1010, 1, 0, 0);
            t.count(1010, 0, 1, 0);
            assert!(!t.needs_take);
            assert_eq!(t.take(0), (0,0,0));
        }
        t.count(1300, 1, 0, 0);
        t.count(1300, 0, 1, 0);
        assert_eq!(t.take(0), (1001,1001,0));
        assert!(!t.needs_take);
        t.count(1000, 1, 0, 0);
        assert!(t.needs_take);
        assert_eq!(t.take(0), (1,0,0));
        assert!(!t.needs_take);
    }

"""
def apply(root):
    p = Path(root) / TARGET
    raw = p.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == BASE_SHA, "not exact shipped effective 324 frames.rs"
    s = raw.decode()
    for old,new in EDITS:
        assert s.count(old) == 1, old[:80]
        s = s.replace(old,new,1)
    assert s.count(ANCHOR) == 1
    s = s.replace(ANCHOR, TEST + ANCHOR, 1)
    p.write_text(s)
    print("OBHODUS_3622_EXACT_BASE_SOURCE PASS")
if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.flags.optimize:
        raise SystemExit("use exact reconstructed shipped source, assertions required")
    apply(sys.argv[1])
