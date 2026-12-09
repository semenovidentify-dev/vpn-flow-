#!/usr/bin/env python3
"""Bound queue drain retention and reuse the packet pool's release rule."""
from pathlib import Path
import sys
p = Path(sys.argv[1]) / 'olc/olc-vp8channel/src/conn.rs'
s = p.read_text()
if 'fn release_to(' not in s:
    raise SystemExit('3523 requires 3522')
for old, new in [
  [
    "    pub fn drain(&mut self) {\n        while let Some(p) = self.out.pop_front() {\n            self.release(p.data);\n        }\n        if let Some(acks) = self.acks.as_mut() {\n            while let Some(p) = acks.pop_front() {\n                if self.free.len() < FREE_RETAIN {\n                    let mut b = p.data;\n                    b.clear();\n                    self.free.push(b);\n                }\n            }\n        }\n    }",
    "    pub fn drain(&mut self) {\n        Self::drain_to(&mut self.out, &mut self.free);\n        if let Some(acks) = self.acks.as_mut() {\n            Self::drain_to(acks, &mut self.free);\n        }\n    }\n\n    fn drain_to(queue: &mut VecDeque<Packet>, free: &mut Vec<Vec<u8>>) {\n        // Retain buffers in the same FIFO order and under the same size\n        // cap as the ordinary release path. Once full, discard the tail.\n        while free.len() < FREE_RETAIN {\n            let Some(p) = queue.pop_front() else { break; };\n            Self::release_to(free, p.data);\n        }\n        queue.clear();\n    }"
  ],
  [
    "    #[test]\n    fn a_message_goes_out_wrapped_and_crc_checked() {",
    "    #[test]\n    fn pixel3523_drain_retains_only_bounded_buffers_across_both_queues() {\n        let now = Instant::now();\n        for priority in [false, true] {\n            let mut p = Plane::new(1024, priority, KcpConfig::vp8channel_constrained(), now);\n            let packet = |cap| {\n                let mut data = Vec::with_capacity(cap);\n                data.push(9);\n                Packet { data, queued: 1 }\n            };\n            p.out.push_back(packet(PACKET_CAP * 3));\n            p.out.push_back(packet(PACKET_CAP));\n            if let Some(acks) = p.acks.as_mut() {\n                acks.push_back(packet(PACKET_CAP * 3));\n                acks.push_back(packet(PACKET_CAP));\n            }\n            p.drain();\n            assert!(p.out.is_empty());\n            assert!(p.acks.as_ref().is_none_or(|q| q.is_empty()));\n            assert_eq!(p.free.len(), if priority { 2 } else { 1 });\n            assert!(p.free.iter().all(|b| b.is_empty() && b.capacity() <= PACKET_CAP * 2));\n            for _ in 0..FREE_RETAIN * 2 {\n                p.out.push_back(packet(PACKET_CAP));\n                if let Some(acks) = p.acks.as_mut() {\n                    acks.push_back(packet(PACKET_CAP * 3));\n                }\n            }\n            p.drain();\n            assert_eq!(p.free.len(), FREE_RETAIN);\n            assert!(p.out.is_empty());\n            assert!(p.acks.as_ref().is_none_or(|q| q.is_empty()));\n            assert!(p.free.iter().all(|b| b.is_empty() && b.capacity() <= PACKET_CAP * 2));\n            assert!(p.held_bytes() <= FREE_RETAIN * PACKET_CAP * 2);\n            p.trim();\n            assert_eq!(p.held_bytes(), 0);\n        }\n    }\n\n    #[test]\n    fn a_message_goes_out_wrapped_and_crc_checked() {"
  ]
]:
    if s.count(old) != 1:
        raise SystemExit('Unexpected plane drain anchor: ' + old[:100])
    s = s.replace(old, new, 1)
p.write_text(s)
