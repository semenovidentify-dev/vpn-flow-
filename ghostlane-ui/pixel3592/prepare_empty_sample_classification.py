#!/usr/bin/env python3
"""315 source-only: skip impossible datagram classification on empty samples."""
from pathlib import Path
import sys
p = Path(sys.argv[1]) / "olc/olc-vp8channel/src/channel.rs"
s = p.read_text()
old = "        if let Some(packets) = split_datagram_batch_payload(payload) {\n            let mut n = 0;\n            for packet in packets {\n                if let Some(d) = split_datagram_payload(packet) {\n                    if self.handle_datagram(h.src, d, now) {\n                        n += 1;\n                    }\n                }\n            }\n            return Inbound::DatagramBatch(n);\n        }\n        if let Some(d) = split_datagram_payload(payload) {\n            return Inbound::Datagram(self.handle_datagram(h.src, d, now));\n        }\n"
new = "        // Empty carrier keepalives cannot contain either datagram magic.\n        // Skip their classification while preserving peer/epoch/liveness checks below.\n        if !payload.is_empty() {\n            if let Some(packets) = split_datagram_batch_payload(payload) {\n                let mut n = 0;\n                for packet in packets {\n                    if let Some(d) = split_datagram_payload(packet) {\n                        if self.handle_datagram(h.src, d, now) {\n                            n += 1;\n                        }\n                    }\n                }\n                return Inbound::DatagramBatch(n);\n            }\n            if let Some(d) = split_datagram_payload(payload) {\n                return Inbound::Datagram(self.handle_datagram(h.src, d, now));\n            }\n        }\n"
assert s.count(old) == 1
assert "mod pixel3589_epoch_energy_tests" in s, "Apply after 314"
s = s.replace(old, new, 1)
# The 3589 test checks real keepalive validation and last_peer_frame.
# Add explicit cases for pre-confirmation, wrong destination, foreign epoch,
# directed keepalive and control keepalive using the existing channel state.
s += r'''
#[cfg(test)]
mod pixel3592_empty_sample_tests {
    use super::*;
    #[test]
    fn pixel3592_empty_samples_preserve_peer_and_epoch_validation() {
        for carrier in [Carrier::Vp8, Carrier::Vp9] {
            let at = Instant::now();
            let cfg = Config {
                channel_id: "empty-sample".into(),
                room_url: "local".into(),
                options: Options::with_defaults(30, 64),
                constrained: true, carrier,
            };
            let mut c = Channel::with_epoch(&cfg, at, 7);
            c.connect(at);
            let t = c.token();
            assert!(matches!(c.handle_incoming_frame(&epoch_header(t, 9, 7), at), Inbound::DataUnconfirmed));
            c.confirm_peer(&format_peer_id(9), at).unwrap();
            let later = at + std::time::Duration::from_secs(1);
            assert!(matches!(c.handle_incoming_frame(&epoch_header(t, 9, 11), later), Inbound::NotForUs));
            assert!(matches!(c.handle_incoming_frame(&epoch_header(t, 11, 7), later), Inbound::DataOtherEpoch));
            assert_eq!(c.last_peer_frame, Some(at));
            assert!(matches!(c.handle_incoming_frame(&epoch_header(t, 9 | CONTROL_EPOCH_FLAG, c.control_epoch()), later), Inbound::ControlKeepalive));
            assert_eq!(c.last_peer_frame, Some(at));
            assert!(matches!(c.handle_incoming_frame(&epoch_header(t, 9, 7), later), Inbound::DataKeepalive));
            assert_eq!(c.last_peer_frame, Some(later));
            c.close(later);
        }
    }
}
'''
p.write_text(s)
print("OBHODUS_315_EMPTY_SAMPLE_SOURCE PASS")
