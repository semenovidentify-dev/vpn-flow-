#!/usr/bin/env python3
"""314 source-only: validated recent SSRC lookup hint, unchanged reader LRU.

Apply after 313 overlays on a disposable native tree. Independent of 3588
and 3589, not invoked by CI. Exact anchors checked before any write.
"""
from pathlib import Path
import sys
p = Path(sys.argv[1]) / "olc/olc-mtslink/src/readers.rs"
s = p.read_text()
changes = [
    ("    held: usize,\n    /// Packets taken so far.", "    held: usize,\n    // Index hint only: validate SSRC before using it, even after swap_remove.\n    recent: Option<usize>,\n    /// Packets taken so far."),
    ("    /// One RTP packet of the room's video; `on_frame` takes each frame its", "    // Most packets of a fragmented frame share the previous SSRC. A stale\n    // hint is harmless: get() bounds-checks and the ID must match exactly.\n    fn reader_index(&self, ssrc: u32) -> Option<usize> {\n        if let Some(at) = self.recent {\n            if self.live.get(at).is_some_and(|l| l.ssrc == ssrc) {\n                return Some(at);\n            }\n        }\n        self.live.iter().position(|l| l.ssrc == ssrc)\n    }\n\n    /// One RTP packet of the room's video; `on_frame` takes each frame its"),
    ("        let (at, fed) = match self.live.iter().position(|l| l.ssrc == ssrc) {", "        let (at, fed) = match self.reader_index(ssrc) {"),
    ("        let live = &mut self.live[at];\n        live.fed = self.count;", "        if self.recent != Some(at) {\n            self.recent = Some(at);\n        }\n        let live = &mut self.live[at];\n        live.fed = self.count;"),
    ("    #[test]\n    fn the_readers_say_what_they_hold() {", "    #[test]\n    fn pixel3590_recent_reader_hint_preserves_lru_and_exact_gauge() {\n        use std::collections::BTreeMap;\n        let mut r = Readers::new();\n        let mut reference = BTreeMap::<u32, u64>::new();\n        let at = Instant::now();\n        let frame = frame(0x5a, 6000);\n        let ps = packets(&frame, 65_534);\n        let mut seed = 0x3590u32;\n        for i in 1..=4096u64 {\n            seed = seed.wrapping_mul(1664525).wrapping_add(1013904223);\n            // Long runs of the same stream plus frequent evictions.\n            let id = if i % 16 < 12 { (i / 16 % 23) as u32 } else { seed % 29 };\n            let mut expected = Fed::Known;\n            if !reference.contains_key(&id) {\n                expected = Fed::New;\n                if reference.len() == MAX_READERS {\n                    let old = *reference.iter().min_by_key(|(_, age)| *age).unwrap().0;\n                    reference.remove(&old);\n                    expected = Fed::Replaced(old);\n                }\n            }\n            reference.insert(id, i);\n            let p = &ps[i as usize % ps.len()];\n            let got = r.push(id, p.seq, p.marker, PT, &p.payload, at, &mut |_| {});\n            assert_eq!(got, expected, \"step {i}\");\n            let mut order: Vec<_> = reference.iter().map(|(&id, &age)| (age, id)).collect();\n            order.sort_unstable();\n            assert_eq!(r.ssrcs(), order.into_iter().map(|(_, id)| id).collect::<Vec<_>>());\n            assert_held_exact(&r);\n            assert_eq!(r.reader_index(id), r.live.iter().position(|l| l.ssrc == id));\n            assert_eq!(r.recent.and_then(|at| r.live.get(at)).map(|l| l.ssrc), Some(id));\n            // Force a stale or invalid hint: never select another SSRC.\n            let saved = r.recent;\n            r.recent = Some(usize::MAX);\n            assert_eq!(r.reader_index(id), saved);\n            assert_eq!(r.reader_index(9999), None);\n            r.recent = Some(0);\n            assert_eq!(r.reader_index(id), saved);\n            r.recent = saved;\n        }\n        let count = r.count;\n        let hint = r.recent;\n        let held = r.held_bytes();\n        assert_eq!(r.push(9999, 0, true, PT, &vec![0; MAX_PACKET_PAYLOAD + 1], at, &mut |_| {}), Fed::Oversize);\n        assert_eq!((r.count, r.recent, r.held_bytes()), (count, hint, held));\n    }\n\n    #[test]\n    fn the_readers_say_what_they_hold() {"),
]
for old, new in changes:
    if s.count(old) != 1:
        raise SystemExit("Unexpected 3590 anchor: " + old[:100])
    s = s.replace(old, new, 1)
p.write_text(s)
print("OBHODUS_314_RECENT_SSRC_SOURCE PASS")
