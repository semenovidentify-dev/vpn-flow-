#!/usr/bin/env python3
"""Limit smux read buffer initialization to the bytes one frame can consume."""
from pathlib import Path
import sys
p = Path(sys.argv[1]) / 'olc/olc-smux/src/stream.rs'
s = p.read_text()
edits = [
  [
    "use crate::state::{flag, set_waker, Shared};",
    "use crate::arena::{Arena, FrameQueue};\nuse crate::state::{flag, set_waker, Shared};"
  ],
  [
    "impl AsyncRead for Stream {",
    "// The queue copies at most one frame's remainder. Only initialize bytes\n// that can be copied, not the entire caller's unfilled ReadBuf.\nfn read_frame_into(q: &mut FrameQueue, arena: &mut Arena, buf: &mut ReadBuf<'_>) -> usize {\n    let Some(front) = q.front_len(arena) else {\n        return 0;\n    };\n    let n = front.min(buf.remaining());\n    q.read_front(arena, buf.initialize_unfilled_to(n))\n}\n\nimpl AsyncRead for Stream {"
  ],
  [
    "            let n = s.rx.read_front(arena, buf.initialize_unfilled());",
    "            let n = read_frame_into(&mut s.rx, arena, buf);"
  ]
]
for old, new in edits:
    if s.count(old) != 1:
        raise SystemExit('Unexpected smux read anchor: ' + old[:100])
    s = s.replace(old, new, 1)
if 'mod pixel3515_readbuf_tests' in s:
    raise SystemExit('smux read overlay already present')
s += "\n#[cfg(test)]\nmod pixel3515_readbuf_tests {\n    use super::*;\n    use std::mem::MaybeUninit;\n\n    #[test]\n    fn pixel3515_frame_read_initializes_only_consumed_prefix() {\n        let mut a = Arena::new(0);\n        let mut q = FrameQueue::default();\n        q.push(&mut a, b\"hello\");\n        q.push(&mut a, &[]);\n        q.push(&mut a, &[9; 5000]);\n\n        // Preserve the old header accounting and frame boundaries even\n        // when a marker frame yields zero bytes.\n        for limit in [3usize, 16384, 16384, 2048, 16384, 16384] {\n            let mut raw = vec![MaybeUninit::<u8>::uninit(); limit];\n            let mut buf = ReadBuf::uninit(&mut raw);\n            let before = q.stored();\n            let n = read_frame_into(&mut q, &mut a, &mut buf);\n            let headers = before - q.stored() - n;\n            assert_eq!(buf.initialized().len(), n);\n            buf.advance(n);\n            match limit {\n                3 => { assert_eq!(buf.filled(), b\"hel\"); assert_eq!(headers, 2); }\n                2048 => { assert_eq!(buf.filled(), &[9; 2048]); assert_eq!(headers, 2); }\n                _ => {}\n            }\n            // All states (remainder, marker, empty) checked by oracle below.\n        }\n        assert!(q.is_empty());\n    }\n\n    #[test]\n    fn pixel3515_bounded_read_matches_original_frame_queue() {\n        let (mut a, mut b) = (Arena::new(0), Arena::new(0));\n        let (mut old, mut new) = (FrameQueue::default(), FrameQueue::default());\n        let big = vec![0x5a; 10000];\n        for data in [&b\"hello\"[..], &[][..], &big[..], &b\"end\"[..]] {\n            old.push(&mut a, data);\n            new.push(&mut b, data);\n        }\n        for limit in [3usize, 16384, 16384, 4096, 4096, 16384, 16384, 16384] {\n            let mut raw = vec![MaybeUninit::<u8>::uninit(); limit];\n            let mut buf = ReadBuf::uninit(&mut raw);\n            let mut expected = vec![0u8; limit];\n            let old_before = old.stored();\n            let new_before = new.stored();\n            let n0 = old.read_front(&mut a, &mut expected);\n            let n1 = read_frame_into(&mut new, &mut b, &mut buf);\n            assert_eq!(n0, n1);\n            assert_eq!(buf.initialized().len(), n1);\n            buf.advance(n1);\n            assert_eq!(buf.filled(), &expected[..n0]);\n            assert_eq!(old_before - old.stored(), new_before - new.stored());\n            assert_eq!(old.is_empty(), new.is_empty());\n            assert_eq!(a.in_use(), b.in_use());\n        }\n        assert!(old.is_empty() && new.is_empty());\n    }\n}\n"
p.write_text(s)
