#!/usr/bin/env python3
"""Avoid unnecessary KCP segment walks during output queue classification."""
from pathlib import Path
import sys
p = Path(sys.argv[1]) / 'olc/olc-vp8channel/src/conn.rs'
s = p.read_text()
for old, new in [
  [
    "/// `kcpPlane`: a queue to the writer and the session that fills it, which\n",
    "#[derive(Debug, Clone, Copy, PartialEq, Eq)]\nenum OutputRoute {\n    Normal,\n    Ack,\n    Probe,\n}\n\n// Avoid walking segment lengths when neither the hold nor an available\n// priority queue can change the packet's destination.\nfn output_route(packet: &[u8], holding: bool, ack_room: bool) -> OutputRoute {\n    if !holding && !ack_room {\n        return OutputRoute::Normal;\n    }\n    if answers(packet) {\n        if ack_room && !pushes(packet) {\n            return OutputRoute::Ack;\n        }\n    } else if holding && pushes(packet) {\n        return OutputRoute::Probe;\n    }\n    OutputRoute::Normal\n}\n\n/// `kcpPlane`: a queue to the writer and the session that fills it, which\n"
  ],
  [
    "            let push = pushes(p);\n            let answer = answers(p);\n            if rt.hold_every != 0 && !answer && push {\n                rt.probe_buf.clear();\n                rt.probe_buf.extend_from_slice(p);\n                rt.sess.pop_output();\n                continue;\n            }\n            if let (Some(acks), true) = (self.acks.as_mut(), answer && !push) {\n                if acks.len() < ACK_QUEUE {\n                    let packet = Self::wrap(&mut self.free, &rt.hdr, p, now_ns);\n                    acks.push_back(packet);\n                    rt.sess.pop_output();\n                    continue;\n                }\n            }",
    "            let ack_room = self.acks.as_ref().is_some_and(|q| q.len() < ACK_QUEUE);\n            match output_route(p, rt.hold_every != 0, ack_room) {\n                OutputRoute::Probe => {\n                    rt.probe_buf.clear();\n                    rt.probe_buf.extend_from_slice(p);\n                    rt.sess.pop_output();\n                    continue;\n                }\n                OutputRoute::Ack => {\n                    let acks = self.acks.as_mut().expect(\"priority queue has room\");\n                    let packet = Self::wrap(&mut self.free, &rt.hdr, p, now_ns);\n                    acks.push_back(packet);\n                    rt.sess.pop_output();\n                    continue;\n                }\n                OutputRoute::Normal => {}\n            }"
  ],
  [
    "    #[test]\n    fn a_full_queue_leaves_the_packet_in_kcp() {",
    "    #[test]\n    fn pixel3521_output_route_matches_eager_classification() {\n        use crate::segment::{CMD_WASK, CMD_WINS, LEN_OFF};\n        let cmds = [CMD_PUSH, CMD_ACK, CMD_WASK, CMD_WINS, 0, 255];\n        let check = |packet: &[u8]| {\n            for holding in [false, true] {\n                for ack_room in [false, true] {\n                    let push = pushes(packet);\n                    let answer = answers(packet);\n                    let expected = if holding && !answer && push {\n                        OutputRoute::Probe\n                    } else if ack_room && answer && !push {\n                        OutputRoute::Ack\n                    } else {\n                        OutputRoute::Normal\n                    };\n                    assert_eq!(output_route(packet, holding, ack_room), expected);\n                }\n            }\n        };\n        check(&[]);\n        for first in cmds {\n            for second in cmds {\n                for third in cmds {\n                    let mut packet = seg(first, 7, 0);\n                    packet.extend(seg(second, 8, 3));\n                    packet.extend(seg(third, 9, 17));\n                    for len in 0..=packet.len() {\n                        check(&packet[..len]);\n                    }\n                    packet[LEN_OFF..LEN_OFF + 4].copy_from_slice(&u32::MAX.to_le_bytes());\n                    check(&packet);\n                }\n            }\n        }\n    }\n\n    #[test]\n    fn a_full_queue_leaves_the_packet_in_kcp() {"
  ]
]:
    if s.count(old) != 1:
        raise SystemExit('Unexpected output classification anchor: ' + old[:100])
    s = s.replace(old, new, 1)
p.write_text(s)
