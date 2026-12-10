#!/usr/bin/env python3
"""Optional native experiment: skip unchanged local RTP reader capacity writes.
Apply only after 315 native overlays, in a disposable tree. Not selected by CI.
"""
from pathlib import Path
import sys
if sys.flags.optimize:
    raise SystemExit("3607 requires assertions")
p = Path(sys.argv[1]) / "olc/olc-mtslink/src/readers.rs"
source = p.read_text()
edits = [
    ("        let current = live.reader.held_bytes();\n        self.held = self.held - live.held + current;\n        live.held = current;", "        let current = live.reader.held_bytes();\n        // Keep exact capacity accounting, but avoid rewriting unchanged\n        // per-track and aggregate counters in the steady-state receive path.\n        if current != live.held {\n            self.held = self.held - live.held + current;\n            live.held = current;\n        }"),
    ("    #[test]\n    fn pixel3590_recent_reader_hint_preserves_lru_and_exact_gauge() {", "    #[test]\n    fn pixel3607_unchanged_reader_capacity_keeps_exact_gauge() {\n        let mut r = Readers::new();\n        let now = Instant::now();\n        let small = frame(0x51, 16);\n        let mut stable = 0usize;\n        let mut completed = 0usize;\n        // The small complete VP9 samples and growing/evicted fragmented\n        // tracks exercise both unchanged and changed capacity paths.\n        for seq in 0..512u16 {\n            let ps = packets(&small, seq);\n            assert_eq!(ps.len(), 1);\n            let before = r.held_bytes();\n            let p = &ps[0];\n            r.push(1, p.seq, p.marker, PT, &p.payload, now,\n                &mut |_| completed += 1);\n            assert_held_exact(&r);\n            if before == r.held_bytes() { stable += 1; }\n        }\n        assert_eq!(completed, 512);\n        assert!(stable > 0);\n        let big = packets(&frame(0xa6, 8000), 65532);\n        assert!(big.len() > 2);\n        for id in 2..30 {\n            for p in [&big[0], &big[2], &big[1]] {\n                r.push(id, p.seq, p.marker, PT, &p.payload, now, &mut |_| {});\n                assert_held_exact(&r);\n            }\n        }\n        let before = r.held_bytes();\n        assert_eq!(r.push(99, 0, true, PT, &vec![0; MAX_PACKET_PAYLOAD + 1],\n            now, &mut |_| {}), Fed::Oversize);\n        assert_eq!(r.held_bytes(), before);\n        assert_held_exact(&r);\n    }\n\n    #[test]\n    fn pixel3590_recent_reader_hint_preserves_lru_and_exact_gauge() {"),
]
assert "fn assert_held_exact(r: &Readers)" in source
for before, after in edits:
    assert source.count(before) == 1, before[:100]
    source = source.replace(before, after, 1)
assert source.count("fn pixel3607_unchanged_reader_capacity_keeps_exact_gauge()") == 1
p.write_text(source)
print("OBHODUS_317_READER_CAPACITY_SOURCE PASS")
