#!/usr/bin/env python3
"""Maintain exact MTS Link reader capacity gauge without scanning unaffected tracks."""
from pathlib import Path
import sys
p = Path(sys.argv[1]) / "olc/olc-mtslink/src/readers.rs"
s = p.read_text()
edits = [
  [
    "    reader: TrackReader,\n}",
    "    reader: TrackReader,\n    // Last observed capacity of this track; only push mutates the reader.\n    held: usize,\n}"
  ],
  [
    "    live: Vec<Live>,\n",
    "    live: Vec<Live>,\n    // Exact sum of the capacities reported by all live readers.\n    held: usize,\n"
  ],
  [
    "        self.live.iter().map(|l| l.reader.held_bytes()).sum()",
    "        self.held"
  ],
  [
    "                    fed = Fed::Replaced(self.live.swap_remove(oldest).ssrc);",
    "                    let removed = self.live.swap_remove(oldest);\n                    self.held -= removed.held;\n                    fed = Fed::Replaced(removed.ssrc);"
  ],
  [
    "                self.live.push(Live {\n                    ssrc,\n                    fed: 0,\n                    reader: TrackReader::new(Carrier::Vp9, MIME_VP9)\n                        .expect(\"the VP9 carrier reads VP9\"),\n                });",
    "                let reader = TrackReader::new(Carrier::Vp9, MIME_VP9)\n                    .expect(\"the VP9 carrier reads VP9\");\n                let held = reader.held_bytes();\n                self.held += held;\n                self.live.push(Live {\n                    ssrc,\n                    fed: 0,\n                    reader,\n                    held,\n                });"
  ],
  [
    "        live.reader\n            .push(seq, marker, payload_type, payload, now, on_frame);\n        fed",
    "        live.reader\n            .push(seq, marker, payload_type, payload, now, on_frame);\n        // No other track is mutated by push. Preserve the exact capacity\n        // gauge, including growth, trimming and track replacement.\n        let current = live.reader.held_bytes();\n        self.held = self.held - live.held + current;\n        live.held = current;\n        fed"
  ],
  [
    "    /// The bound the budget carries.\n    #[test]",
    "    fn assert_held_exact(r: &Readers) {\n        let expected: usize = r.live.iter().map(|l| l.reader.held_bytes()).sum();\n        assert_eq!(r.held_bytes(), expected);\n        assert!(expected <= READERS_HELD);\n        for l in &r.live {\n            assert_eq!(l.held, l.reader.held_bytes());\n        }\n    }\n\n    #[test]\n    fn pixel3510_held_gauge_matches_full_scan_after_every_packet() {\n        use std::time::Duration;\n        use olc_vp8channel::rtp_reader::HeldGauge;\n\n        let mut r = Readers::new();\n        let gauge = HeldGauge::default();\n        let guard = gauge.guard();\n        let now = Instant::now();\n        let mut got = Vec::new();\n        assert_held_exact(&r);\n        let mut push = |r: &mut Readers, id, p: &RtpPacket, at| {\n            let result = r.push(id, p.seq, p.marker, PT, &p.payload, at,\n                &mut |f| got.push(f.to_vec()));\n            assert_held_exact(r);\n            guard.set(r.held_bytes());\n            assert_eq!(gauge.get(), r.held_bytes());\n            result\n        };\n\n        // Nine simultaneous partial frames with sequence wrap.\n        let f = frame(0x5a, 6000);\n        let ps = packets(&f, 65_534);\n        assert!(ps.len() >= 4);\n        for id in 1..=9 {\n            assert_eq!(push(&mut r, id, &ps[0], now), Fed::New);\n        }\n        // Out of order, duplicate, then gap filled on each track.\n        for id in 1..=9 {\n            assert_eq!(push(&mut r, id, &ps[2], now), Fed::Known);\n            assert_eq!(push(&mut r, id, &ps[2], now), Fed::Known);\n            assert_eq!(push(&mut r, id, &ps[1], now), Fed::Known);\n        }\n        // Complete each frame; trimming is accounted exactly.\n        for id in 1..=9 {\n            for p in &ps[3..] {\n                push(&mut r, id, p, now);\n            }\n        }\n        // Recreate partial frames, evict live tracks, expire a gap.\n        let ps = packets(&frame(0xa5, 8000), 400);\n        for id in 10..=30 {\n            assert!(matches!(push(&mut r, id, &ps[0], now), Fed::Replaced(_)));\n            push(&mut r, id, &ps[2], now);\n            push(&mut r, id, &ps[3], now + Duration::from_millis(301));\n        }\n        let oversize = RtpPacket { seq: 1, timestamp: 1, marker: true,\n            payload: vec![0; MAX_PACKET_PAYLOAD + 1] };\n        let before = r.held_bytes();\n        assert_eq!(push(&mut r, 999, &oversize, now), Fed::Oversize);\n        assert_eq!(r.held_bytes(), before);\n        let malformed = RtpPacket { seq: 402, timestamp: 1, marker: false,\n            payload: vec![] };\n        push(&mut r, 30, &malformed, now + Duration::from_millis(302));\n        drop(push);\n        assert_eq!(got.len(), 9);\n        for f0 in got {\n            assert_eq!(&f0[TOKEN_OFF..], &f[TOKEN_OFF..]);\n        }\n        drop(r);\n        drop(guard);\n        assert_eq!(gauge.get(), 0);\n    }\n\n    /// The bound the budget carries.\n    #[test]"
  ]
]
for old, new in edits:
    if s.count(old) != 1:
        raise SystemExit("Unexpected MTS Link reader anchor: " + old[:100])
    s = s.replace(old, new, 1)
p.write_text(s)
