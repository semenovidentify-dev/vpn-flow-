#!/usr/bin/env python3
"""Avoid zeroing already initialized KCP short-read storage."""
from pathlib import Path
import sys
root = Path(sys.argv[1]) / 'olc/olc-kcp/src'
for name, old, new in [
  [
    "session.rs",
    "            self.recvbuf.clear();\n            self.recvbuf.resize(size, 0);\n            self.kcp.recv(&mut self.recvbuf);",
    "            // The previous segment is fully consumed here. recv overwrites\n            // exactly peek_size() bytes, so retain the initialized prefix\n            // instead of zeroing it again before copying the next segment.\n            self.recvbuf.resize(size, 0);\n            self.kcp.recv(&mut self.recvbuf);"
  ],
  [
    "tests.rs",
    "#[test]\nfn itimediff_wraps_as_go() {",
    "#[test]\nfn pixel3516_short_reads_reuse_initialized_segment_buffer() {\n    let now = Instant::now();\n    let mut a = Session::new(Config::vp8channel_constrained(), now);\n    let mut b = Session::new(Config::vp8channel_constrained(), now);\n    // Vary sizes to exercise grow, same size, shrink and grow again.\n    // The short prefix forces Session's internal remainder buffer.\n    for (i, len) in [1200usize, 1200, 7, 1376, 32, 800, 800].into_iter().enumerate() {\n        let data = pattern(len, (i * 19) as u8);\n        let at = now + Duration::from_millis((i * 20) as u64);\n        a.write(&[&data], at).unwrap();\n        for p in drain(&mut a) {\n            b.input(&p, at);\n        }\n        let mut prefix = [0u8; 3];\n        assert_eq!(b.read(&mut prefix), Some(3));\n        assert_eq!(&prefix, &data[..3]);\n        assert!(b.readable());\n        // Trim may release free storage, but not the unread remainder.\n        if i == 3 {\n            b.trim();\n        }\n        let mut rest = vec![0xFF; len - 3];\n        assert_eq!(b.read(&mut rest), Some(len - 3));\n        assert_eq!(&rest[..], &data[3..]);\n        assert!(!b.readable());\n        assert_eq!(b.read(&mut prefix), None);\n        if i == 4 {\n            b.trim();\n        }\n        for ack in drain(&mut b) {\n            a.input(&ack, at + Duration::from_millis(1));\n        }\n    }\n    // A direct full read after buffered reads remains exact.\n    a.write(&[b\"fresh\"], now + Duration::from_millis(200)).unwrap();\n    for p in drain(&mut a) {\n        b.input(&p, now + Duration::from_millis(201));\n    }\n    let mut direct = [0u8; 64];\n    assert_eq!(b.read(&mut direct), Some(5));\n    assert_eq!(&direct[..5], b\"fresh\");\n    assert!(!b.readable());\n    b.trim();\n}\n\n#[test]\nfn itimediff_wraps_as_go() {"
  ]
]:
    p = root / name
    s = p.read_text()
    if s.count(old) != 1:
        raise SystemExit('Unexpected KCP short-read anchor: ' + name)
    p.write_text(s.replace(old, new, 1))
