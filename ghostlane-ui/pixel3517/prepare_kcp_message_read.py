#!/usr/bin/env python3
"""Bound KCP message body initialization to the next readable segment."""
from pathlib import Path
import sys
root = Path(sys.argv[1]) / 'olc/olc-kcp/src'
for name, old, new in [
  [
    "session.rs",
    "    /// Whether [`Session::read`] would return bytes.\n",
    "    /// Size of the next readable remainder or KCP message, without\n    /// consuming it. Zero means an empty segment needs normal read handling.\n    pub(crate) fn peek_read_len(&self) -> Option<usize> {\n        if self.bufptr < self.recvbuf.len() {\n            return Some(self.recvbuf.len() - self.bufptr);\n        }\n        let size = self.kcp.peek_size();\n        if size < 0 { None } else { Some(size as usize) }\n    }\n\n    /// Whether [`Session::read`] would return bytes.\n"
  ],
  [
    "message.rs",
    "                let want = (self.need - have).min(INITIAL_RESERVE);\n                self.body.resize(have + want, 0);",
    "                let want = (self.need - have).min(INITIAL_RESERVE);\n                // No data can arrive while we own the session mutably.\n                // Bound initialization to the next readable segment instead\n                // of repeatedly zeroing the entire outstanding message.\n                let want = match session.peek_read_len() {\n                    None => return Ok(None),\n                    Some(0) => want, // read() skips empty segments as before\n                    Some(n) => want.min(n),\n                };\n                self.body.resize(have + want, 0);"
  ],
  [
    "tests.rs",
    "#[test]\nfn itimediff_wraps_as_go() {",
    "#[test]\nfn pixel3517_message_reader_handles_delayed_reordered_segments() {\n    let now = Instant::now();\n    let mut a = Session::new(Config::vp8channel_constrained(), now);\n    let mut b = Session::new(Config::vp8channel_constrained(), now);\n    // The remote KCP window starts at 32 until the first regular ACK.\n    // Warm up through the public session API, without weakening windows.\n    let mut r = Reader::new();\n    message::send(&mut a, b\"warm\", now).unwrap();\n    for p in drain(&mut a) {\n        b.input(&p, now);\n    }\n    assert_eq!(r.next(&mut b).unwrap().as_deref(), Some(&b\"warm\"[..]));\n    for p in drain(&mut b) {\n        a.input(&p, now + Duration::from_millis(1));\n    }\n    assert!(a.kcp().rmt_wnd >= 45);\n    let now = now + Duration::from_millis(10);\n    let data = pattern(61_440, 73);\n    message::send(&mut a, &data, now).unwrap();\n    let packets = drain(&mut a);\n    assert!(packets.len() >= 45);\n    assert_eq!(r.next(&mut b).unwrap(), None);\n    b.input(&packets[0], now);\n    assert_eq!(r.next(&mut b).unwrap(), None);\n    let held = r.held_bytes();\n    for _ in 0..64 {\n        assert_eq!(r.next(&mut b).unwrap(), None);\n        assert_eq!(r.held_bytes(), held);\n    }\n    // A gap and duplicate must not cause premature message delivery.\n    b.input(&packets[2], now);\n    b.input(&packets[2], now);\n    assert_eq!(r.next(&mut b).unwrap(), None);\n    b.input(&packets[1], now);\n    assert_eq!(r.next(&mut b).unwrap(), None);\n    for p in &packets[3..packets.len()-1] {\n        b.input(p, now);\n        assert_eq!(r.next(&mut b).unwrap(), None);\n    }\n    b.input(packets.last().unwrap(), now);\n    assert_eq!(r.next(&mut b).unwrap(), Some(data));\n    assert_eq!(r.next(&mut b).unwrap(), None);\n    assert_eq!(r.held_bytes(), 0);\n}\n\n#[test]\nfn itimediff_wraps_as_go() {"
  ]
]:
    p = root / name
    s = p.read_text()
    if s.count(old) != 1:
        raise SystemExit('Unexpected KCP message anchor: ' + name)
    p.write_text(s.replace(old, new, 1))
