#!/usr/bin/env python3
"""313 source-only: avoid unchanged RTP gauge writes and assert fast-path coverage."""
from pathlib import Path
import sys
root = Path(sys.argv[1])
pending = {}
for name, old, new in [["olc/olc-vp8channel/src/rtp_reader.rs","    pub fn set(&self, bytes: usize) {\n        self.0.store(bytes, Ordering::Relaxed);\n    }","    pub fn set(&self, bytes: usize) {\n        // This is a sampled diagnostic gauge, not a notification or a\n        // publication barrier. Avoid writing the shared cache line when\n        // the observed capacity is already current. Read the actual\n        // atomic, not a per-guard cache: generations can overlap.\n        if self.0.load(Ordering::Relaxed) != bytes {\n            self.0.store(bytes, Ordering::Relaxed);\n        }\n    }"],["olc/olc-vp8channel/src/rtp_reader.rs","    #[test]\n    fn the_held_gauge_reads_what_the_sink_set_and_zero_once_it_goes() {","    #[test]\n    fn pixel3587_held_gauge_tracks_changes_and_overlapping_guards() {\n        let gauge = HeldGauge::default();\n        let a = gauge.guard();\n        for n in [0, 0, 1024, 1024, 1024, 8192, 8192, 0, 0] {\n            a.set(n);\n            assert_eq!(gauge.get(), n);\n        }\n        let b = gauge.guard();\n        a.set(2048);\n        b.set(4096);\n        assert_eq!(gauge.get(), 4096);\n        a.set(2048);\n        assert_eq!(gauge.get(), 2048);\n        drop(b);\n        assert_eq!(gauge.get(), 0);\n        // A per-guard cache of 2048 would incorrectly suppress this write.\n        a.set(2048);\n        assert_eq!(gauge.get(), 2048);\n        drop(a);\n        assert_eq!(gauge.get(), 0);\n    }\n\n    #[test]\n    fn the_held_gauge_reads_what_the_sink_set_and_zero_once_it_goes() {"],["olc/olc-vp8channel/src/rtp.rs","                    let actual = match b.try_packetize_single_vp9(sample, duration) {","                    let eligible = matches!(&candidate.payloader, Payloader::Vp9(_))\n                        && expected.len() == 1;\n                    let single = b.try_packetize_single_vp9(sample, duration);\n                    // The differential test must fail if the optimization\n                    // silently falls back on every short VP9 sample.\n                    assert_eq!(single.is_some(), eligible);\n                    let actual = match single {"]]:
    p = root / name
    s = pending.get(p, p.read_text())
    if s.count(old) != 1:
        raise SystemExit("Unexpected 3587 anchor: " + name + " " + old[:80])
    pending[p] = s.replace(old, new, 1)
for p, s in pending.items():
    p.write_text(s)
print("OBHODUS_313_RTP_GAUGE PASS")
