#!/usr/bin/env python3
"""312 active PlaneIo: zero-length read completes without locking or waiting."""
from pathlib import Path
import sys
root = Path(sys.argv[1])
pending = {}
for name, old, new in [
    ("olc/olc-client/src/plane.rs", "        let lane = &self.lane;\n        let mut st = lane.lock();\n        let n = read_plane_prefix(&mut st.rx, buf);", "        if buf.remaining() == 0 {\n            return Poll::Ready(Ok(()));\n        }\n        let lane = &self.lane;\n        let mut st = lane.lock();\n        let n = read_plane_prefix(&mut st.rx, buf);"),
    ("olc/olc-client/src/vp8link.rs", "            a.link.set_data(Some(al.clone()));\n            b.link.set_data(Some(bl.clone()));\n            let frames: Vec<Vec<u8>>", "            a.link.set_data(Some(al.clone()));\n            b.link.set_data(Some(bl.clone()));\n            // The empty read must complete immediately on an idle live lane.\n            // Poll directly so AsyncReadExt cannot short-circuit the test.\n            {\n                use std::pin::Pin;\n                use std::task::{Context, Poll, Waker};\n                use tokio::io::{AsyncRead, ReadBuf};\n                let mut cx = Context::from_waker(Waker::noop());\n                let mut empty = [];\n                let mut read = ReadBuf::new(&mut empty);\n                assert!(matches!(Pin::new(&mut aio).poll_read(&mut cx, &mut read), Poll::Ready(Ok(()))));\n                assert!(read.filled().is_empty());\n            }\n            let frames: Vec<Vec<u8>>"),
]:
    p = root / name
    s = pending.get(p, p.read_text())
    if s.count(old) != 1:
        raise SystemExit("Unexpected anchor: " + name + " " + old[:80])
    pending[p] = s.replace(old, new, 1)
for p, s in pending.items():
    p.write_text(s)
