#!/usr/bin/env python3
"""Recycle one completed UDP batch buffer with explicit trim and accounting."""
from pathlib import Path
import sys
root = Path(sys.argv[1]) / 'olc/olc-vp8channel/src'
for name, old, new in [
  [
    "writer.rs",
    "    pending_datagram: Option<Vec<u8>>,\n",
    "    pending_datagram: Option<Vec<u8>>,\n    // One bounded scratch allocation, returned only after a successful write.\n    datagram_scratch: Vec<u8>,\n"
  ],
  [
    "writer.rs",
    "            pending_datagram: None,\n",
    "            pending_datagram: None,\n            datagram_scratch: Vec::new(),\n"
  ],
  [
    "writer.rs",
    "    /// `drainDatagram`: false when a sample waits for the next tick.\n",
    "    pub(crate) fn datagram_scratch_bytes(&self) -> usize {\n        self.datagram_scratch.capacity()\n    }\n\n    pub(crate) fn trim_datagram_scratch(&mut self) {\n        self.datagram_scratch = Vec::new();\n    }\n\n    fn recycle_datagram_batch(&mut self, mut sample: Vec<u8>) {\n        // A pending route can also be a plain OLUD frame. Retain only\n        // completed OLUB samples, never a refused or deferred frame.\n        if sample.capacity() <= MAX_PAYLOAD_SIZE\n            && sample.capacity() > self.datagram_scratch.capacity()\n            && sample.get(EPOCH_HDR_LEN..)\n                .is_some_and(|p| p.starts_with(&DATAGRAM_BATCH_MAGIC))\n        {\n            sample.clear();\n            self.datagram_scratch = sample;\n        }\n    }\n\n    /// `drainDatagram`: false when a sample waits for the next tick.\n"
  ],
  [
    "writer.rs",
    "                self.pending_datagram = Some(s);\n                return false;\n            }\n        }\n        while let Some(frame) = t.datagram.pop_front() {",
    "                self.pending_datagram = Some(s);\n                return false;\n            }\n            self.recycle_datagram_batch(s);\n        }\n        while let Some(frame) = t.datagram.pop_front() {"
  ],
  [
    "writer.rs",
    "            // A deferred route belongs to the next tick, not a later batch.\n",
    "            self.recycle_datagram_batch(sample);\n            // A deferred route belongs to the next tick, not a later batch.\n"
  ],
  [
    "writer.rs",
    "        let mut sample = Vec::with_capacity(capacity);\n",
    "        let mut sample = std::mem::take(&mut self.datagram_scratch);\n        sample.clear();\n        sample.reserve_exact(capacity);\n"
  ],
  [
    "writer.rs",
    "        self.pending_datagram = None;\n    }\n}",
    "        self.pending_datagram = None;\n        self.trim_datagram_scratch();\n    }\n}"
  ],
  [
    "channel.rs",
    "            + self.dress_buf.capacity()\n",
    "            + self.dress_buf.capacity()\n            + self.writer.datagram_scratch_bytes()\n"
  ],
  [
    "channel.rs",
    "        self.dress_buf = Vec::new();\n",
    "        self.dress_buf = Vec::new();\n        self.writer.trim_datagram_scratch();\n"
  ],
  [
    "writer.rs",
    "    #[test]\n    fn datagrams_to_one_peer_batch_and_other_routes_wait() {",
    "    #[test]\n    fn pixel3519_completed_udp_batch_reuses_storage_and_trim_releases_it() {\n        let mut r = Rig::new();\n        let mut w = Writer::new(1_000_000_000 / 60);\n        let h = epoch_header(1, 2, 9);\n        let frames = || [datagram_frame(&h, b\"alpha\").unwrap(),\n            datagram_frame(&h, b\"beta\").unwrap()];\n        r.datagram.extend(frames());\n        r.tick(&mut w, 1);\n        assert!(r.datagram.is_empty());\n        assert_eq!(r.written.len(), 1);\n        let first = r.written[0].0.clone();\n        let cap = w.datagram_scratch_bytes();\n        assert!(cap > 0 && cap <= MAX_PAYLOAD_SIZE);\n        let ptr = w.datagram_scratch.as_ptr();\n        for i in 2..10 {\n            r.datagram.extend(frames());\n            r.tick(&mut w, i);\n            assert_eq!(w.datagram_scratch.as_ptr(), ptr);\n            assert_eq!(w.datagram_scratch_bytes(), cap);\n        }\n        assert!(r.written.iter().all(|(s, _)| s == &first));\n        w.trim_datagram_scratch();\n        assert_eq!(w.datagram_scratch_bytes(), 0);\n        r.datagram.extend(frames());\n        r.tick(&mut w, 10);\n        assert!(w.datagram_scratch_bytes() > 0);\n        w.release(&mut r.control, &mut r.data);\n        assert_eq!(w.datagram_scratch_bytes(), 0);\n    }\n\n    #[test]\n    fn pixel3519_refused_batch_stays_owned_until_success() {\n        let mut r = Rig::new();\n        let mut w = Writer::new(1_000_000_000 / 60);\n        let h = epoch_header(1, 2, 9);\n        r.datagram.extend([datagram_frame(&h, b\"a\").unwrap(),\n            datagram_frame(&h, b\"b\").unwrap()]);\n        r.refuse = 2;\n        r.tick(&mut w, 1);\n        assert!(r.written.is_empty());\n        let pending = w.pending_datagram().unwrap().to_vec();\n        let ptr = w.pending_datagram().unwrap().as_ptr();\n        assert_eq!(w.datagram_scratch_bytes(), 0);\n        w.trim_datagram_scratch();\n        r.tick(&mut w, 2);\n        assert_eq!(w.pending_datagram(), Some(pending.as_slice()));\n        assert_eq!(w.pending_datagram().unwrap().as_ptr(), ptr);\n        r.tick(&mut w, 3);\n        assert_eq!(r.written[0].0, pending);\n        assert!(w.pending_datagram().is_none());\n        assert_eq!(w.datagram_scratch.as_ptr(), ptr);\n    }\n\n    #[test]\n    fn datagrams_to_one_peer_batch_and_other_routes_wait() {"
  ]
]:
    p = root / name
    s = p.read_text()
    if s.count(old) != 1:
        raise SystemExit('Unexpected UDP batch scratch anchor: ' + name)
    p.write_text(s.replace(old, new, 1))
