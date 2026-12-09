#!/usr/bin/env python3
"""311 source-only: avoid receive-queue high-water accounting with RxStats off."""
from pathlib import Path
import sys
p = Path(sys.argv[1]) / "olc/olc-rtc/src/peer.rs"
s = p.read_text()
for old, new in [
    ("            reads: Arc::new(ReadCounts::default()),", "            reads: Arc::new(ReadCounts { track_high: rx_stats, ..ReadCounts::default() }),"),
    ("struct ReadCounts {\n    /// Datagrams read off the socket", "struct ReadCounts {\n    /// Immutable per-peer flag; high-water is consumed only by RxStats.\n    track_high: bool,\n    /// Datagrams read off the socket"),
    ("            let depth = queue.max_capacity() - queue.capacity();\n            counts.high.fetch_max(depth, Ordering::Relaxed);", "            if counts.track_high {\n                let depth = queue.max_capacity() - queue.capacity();\n                counts.high.fetch_max(depth, Ordering::Relaxed);\n            }"),
    ("        let counts = ReadCounts::default();\n        let made = Cell::new(0);", "        let counts = ReadCounts { track_high: true, ..ReadCounts::default() };\n        let made = Cell::new(0);"),
    ("            let counts = Arc::new(ReadCounts::default());\n            let (queue, mut taken) = mpsc::channel(4);", "            let counts = Arc::new(ReadCounts { track_high: true, ..ReadCounts::default() });\n            let (queue, mut taken) = mpsc::channel(4);"),
    ("    #[test]\n    fn pixel3543_udp_admission_before_copy_preserves_order_and_counts() {", "    #[test]\n    fn pixel3544_queue_high_water_only_when_diagnostics_enabled() {\n        for track_high in [false, true] {\n            let (tx, mut rx) = mpsc::channel(2);\n            let counts = ReadCounts { track_high, ..ReadCounts::default() };\n            let make = |n| Read::Datagram {\n                data: vec![n],\n                from: \"127.0.0.1:1234\".parse().unwrap(),\n                at: Instant::now(),\n            };\n            assert!(queue_datagram(&tx, &counts, || make(1)));\n            assert!(queue_datagram(&tx, &counts, || make(2)));\n            assert!(queue_datagram(&tx, &counts, || make(3)));\n            assert_eq!(counts.high.swap(0, Ordering::Relaxed), if track_high { 2 } else { 0 });\n            assert_eq!(counts.dropped.load(Ordering::Relaxed), 1);\n            for expected in [1, 2] {\n                match rx.try_recv().unwrap() {\n                    Read::Datagram { data, .. } => assert_eq!(data, [expected]),\n                    _ => panic!(\"unexpected read\"),\n                }\n            }\n            assert!(queue_datagram(&tx, &counts, || make(4)));\n            assert_eq!(counts.high.load(Ordering::Relaxed), usize::from(track_high));\n            match rx.try_recv().unwrap() {\n                Read::Datagram { data, .. } => assert_eq!(data, [4]),\n                _ => panic!(\"unexpected read\"),\n            }\n        }\n    }\n\n    #[test]\n    fn pixel3543_udp_admission_before_copy_preserves_order_and_counts() {"),
]:
    if s.count(old) != 1:
        raise SystemExit("Unexpected 3544 anchor: " + old[:80])
    s = s.replace(old, new, 1)
p.write_text(s)
