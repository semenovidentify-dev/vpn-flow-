#!/usr/bin/env python3
"""309 source-only: receive only the ACK stamp needed by delivery accounting."""
from pathlib import Path
import sys
root = Path(sys.argv[1]) / "olc/olc-vp8channel/src"
for name, old, new in [
    ("frames.rs", "/// `stampsOf`: walks a KCP packet; a length longer than what is left ends\n", "/// Last ACK timestamp for receive-side delivery accounting. The full\n/// stamp parser remains used by paths that also consume PUSH timestamps.\n/// As in stamps_of, inspect the command before checking its body length.\npub(crate) fn last_ack_stamp(mut segs: &[u8]) -> Option<u32> {\n    let mut ack = None;\n    while segs.len() >= OVERHEAD {\n        if segs[CMD_OFF] == CMD_ACK {\n            ack = Some(read_u32_le(segs, TS_OFF));\n        }\n        let size = read_u32_le(segs, LEN_OFF) as usize;\n        let rest = &segs[OVERHEAD..];\n        if size > rest.len() {\n            break;\n        }\n        segs = &rest[size..];\n    }\n    ack\n}\n\n/// `stampsOf`: walks a KCP packet; a length longer than what is left ends\n"),
    ("frames.rs", "    #[test]\n    fn stamps_of_reads_the_last_push_and_ack() {", "    #[test]\n    fn pixel3534_receive_ack_stamp_matches_full_parser() {\n        let mut seed = 0x7d31_90abu32;\n        fn next(seed: &mut u32) -> u32 {\n            *seed = seed.wrapping_mul(1664525).wrapping_add(1013904223);\n            *seed\n        }\n        for i in 0..20000 {\n            let mut p = Vec::new();\n            for _ in 0..(next(&mut seed) % 17) {\n                let cmd = [81u8, 82, 83, 84, 0, 255][(next(&mut seed) % 6) as usize];\n                let ts = next(&mut seed);\n                let len = next(&mut seed) % 97;\n                let start = p.len();\n                p.extend(seg(cmd, ts, len));\n                if next(&mut seed) % 13 == 0 {\n                    p[start + LEN_OFF..start + LEN_OFF + 4]\n                        .copy_from_slice(&u32::MAX.to_le_bytes());\n                }\n            }\n            if !p.is_empty() && i % 3 == 0 {\n                let len = next(&mut seed) as usize % p.len();\n                p.truncate(len);\n            }\n            let reference = stamps_of(&p);\n            assert_eq!(last_ack_stamp(&p), reference.acked.then_some(reference.ack));\n        }\n        assert_eq!(last_ack_stamp(&seg(CMD_ACK, 0, 0)), Some(0));\n        assert_eq!(last_ack_stamp(&seg(CMD_PUSH, 0, 0)), None);\n    }\n\n    #[test]\n    fn stamps_of_reads_the_last_push_and_ack() {"),
    ("conn.rs", "use crate::frames::{stamps_of, DeliveryTrack};", "use crate::frames::{last_ack_stamp, DeliveryTrack};"),
    ("conn.rs", "        let st = stamps_of(body);\n        if st.acked {\n            rt.delivery.count(st.ack, 0, 1, 0);\n        }", "        if let Some(ack) = last_ack_stamp(body) {\n            rt.delivery.count(ack, 0, 1, 0);\n        }"),
]:
    p = root / name
    s = p.read_text()
    if s.count(old) != 1:
        raise SystemExit("Unexpected anchor: " + name + " " + old[:80])
    p.write_text(s.replace(old, new, 1))
