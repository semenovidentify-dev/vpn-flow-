#!/usr/bin/env python3
"""310 source-only: avoid zero-value atomic additions in receive stats."""
from pathlib import Path
import sys
p = Path(sys.argv[1]) / "olc/olc-muxconn/src/conn.rs"
s = p.read_text()
for old, new in [
    ("        self.stats\n            .inbound_bytes\n            .fetch_add(opened.len() as u64, Ordering::Relaxed);\n        self.stats\n            .payload_bytes\n            .fetch_add(scan::stream_payload_len(opened), Ordering::Relaxed);", "        if !opened.is_empty() {\n            self.stats.inbound_bytes.fetch_add(opened.len() as u64, Ordering::Relaxed);\n        }\n        let payload = scan::stream_payload_len(opened);\n        // ACK/control-only SMUX records can contribute zero useful bytes.\n        // The liveness counter is unchanged; avoid a zero-valued atomic RMW.\n        if payload != 0 {\n            self.stats.payload_bytes.fetch_add(payload, Ordering::Relaxed);\n        }"),
    ("    #[test]\n    fn a_full_queue_leaves_the_record_for_later() {", "    #[test]\n    fn pixel3539_zero_payload_records_keep_liveness_counters_exact() {\n        let (mut tx, mut rx) = pair(64);\n        let syn = [2u8, 0, 0, 0, 3, 0, 0, 0];\n        let psh = [2u8, 2, 2, 0, 3, 0, 0, 0, 0x41, 0x42];\n        let nop = [2u8, 1, 0, 0, 0, 0, 0, 0];\n        let control_psh = [2u8, 2, 1, 0, 0, 0, 0, 0, 0x43];\n        let malformed = [0xffu8; 8];\n        let mut inbound = 0u64;\n        let mut useful = 0u64;\n        for (frame, bytes) in [\n            (&syn[..], 0u64), (&psh[..], 2), (&nop[..], 0),\n            (&control_psh[..], 0), (&malformed[..], 0), (&psh[..], 2)\n        ] {\n            let mut record = tx.seal(frame).unwrap().to_vec();\n            assert_eq!(rx.push(&mut record), Push::Taken(frame.len()));\n            inbound += frame.len() as u64;\n            useful += bytes;\n            assert_eq!(rx.stats().inbound_bytes(), inbound);\n            assert_eq!(rx.stats().payload_bytes(), useful);\n            let mut out = [0; 64];\n            assert_eq!(rx.read(&mut out), frame.len());\n            assert_eq!(&out[..frame.len()], frame);\n        }\n    }\n\n    #[test]\n    fn a_full_queue_leaves_the_record_for_later() {"),
]:
    if s.count(old) != 1:
        raise SystemExit("Unexpected 3539 anchor: " + old[:80])
    s = s.replace(old, new, 1)
p.write_text(s)
