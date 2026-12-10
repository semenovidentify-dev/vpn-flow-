#!/usr/bin/env python3
"""314 source-only: cache the immutable broadcast epoch header; avoid idle decode work.

Apply to a disposable reviewed 313 native tree. Independent of 3588 timing
experiment; no cadence, KCP, CRC validation, epoch or carrier changes.
Not called by CI. All exact anchors are checked before writing either file.
"""
from pathlib import Path
import sys
root = Path(sys.argv[1]) / "olc/olc-vp8channel/src"
pending = {}
changes = [
    ("channel.rs", "    local_epoch: u32,\n    peer_epoch: u32,", "    local_epoch: u32,\n    broadcast_header: EpochHeader,\n    peer_epoch: u32,"),
    ("channel.rs", "        let send_window = wnd as usize;\n        Self {\n            base: now,\n            token: binding_token(&cfg.channel_id, &cfg.room_url),\n            local_epoch: epoch,", "        let send_window = wnd as usize;\n        let token = binding_token(&cfg.channel_id, &cfg.room_url);\n        Self {\n            base: now,\n            token,\n            local_epoch: epoch,\n            broadcast_header: epoch_header(token, epoch, 0),"),
    ("channel.rs", "    pub fn epoch_header(&self) -> EpochHeader {\n        epoch_header(self.token, self.local_epoch, 0)\n    }", "    pub fn epoch_header(&self) -> EpochHeader {\n        // Token and local epoch cannot change except at rotate_epoch_header.\n        self.broadcast_header\n    }"),
    ("channel.rs", "                self.local_epoch = next;\n                break;", "                self.local_epoch = next;\n                self.broadcast_header = epoch_header(self.token, next, 0);\n                break;"),
    ("wire.rs", "    (be(CRC_OFF) == epoch_crc(h.token, h.src, h.dst)).then_some(h)", "    // The received bytes already are token || src || dst in big-endian.\n    // Same CRC, without serializing the three decoded values again.\n    (be(CRC_OFF) == crc32fast::hash(&frame[TOKEN_OFF..CRC_OFF])).then_some(h)"),
    ("channel.rs", "        let ns = self.ns(now);\n        if h.src & CONTROL_EPOCH_FLAG != 0 {", "        if h.src & CONTROL_EPOCH_FLAG != 0 {"),
    ("channel.rs", "            deliver_kcp_payload(&mut self.control, payload, now, ns);", "            let ns = self.ns(now);\n            deliver_kcp_payload(&mut self.control, payload, now, ns);"),
    ("channel.rs", "        deliver_kcp_payload(&mut self.data, payload, now, ns);\n        Inbound::Data", "        let ns = self.ns(now);\n        deliver_kcp_payload(&mut self.data, payload, now, ns);\n        Inbound::Data"),
]
for name, old, new in changes:
    p = root / name
    s = pending.get(p, p.read_text())
    if s.count(old) != 1:
        raise SystemExit(f"Unexpected 3589 anchor {name}: {old[:100]!r}")
    pending[p] = s.replace(old, new, 1)
tests = r'''
#[cfg(test)]
mod pixel3589_epoch_energy_tests {
    use super::*;

    #[test]
    fn pixel3589_cached_broadcast_tracks_epoch_restart_and_confirmation() {
        for carrier in [Carrier::Vp8, Carrier::Vp9] {
            let at = Instant::now();
            let cfg = Config {
                channel_id: "epoch-energy".into(),
                room_url: "local".into(),
                options: Options::with_defaults(30, 64),
                constrained: true,
                carrier,
            };
            let mut ch = Channel::with_epoch(&cfg, at, 7);
            ch.connect(at);
            for _ in 0..64 {
                let fresh = epoch_header(ch.token(), ch.local_epoch(), 0);
                assert_eq!(ch.epoch_header(), fresh);
                let mut remote = 9;
                if remote == ch.local_epoch() { remote = 11; }
                ch.confirm_peer(&format_peer_id(remote), at).unwrap();
                assert_eq!(ch.epoch_header(), fresh, "peer confirmation must not change broadcast");
                let input = epoch_header(ch.token(), remote, ch.local_epoch());
                let later = at + Duration::from_secs(1);
                assert!(matches!(ch.handle_incoming_frame(&input, later), Inbound::DataKeepalive));
                assert_eq!(ch.last_peer_frame, Some(later));
                let mut bad = input;
                bad[crate::wire::CRC_OFF] ^= 1;
                assert!(matches!(ch.handle_incoming_frame(&bad, later + Duration::from_secs(1)), Inbound::BadHeader));
                assert_eq!(ch.last_peer_frame, Some(later));
                let control = epoch_header(ch.token(), remote | CONTROL_EPOCH_FLAG, ch.control_epoch());
                assert!(matches!(ch.handle_incoming_frame(&control, later), Inbound::ControlKeepalive));
                ch.restart_planes(later);
                assert_ne!(ch.epoch_header(), fresh, "old epoch must never be reused");
                assert_eq!(ch.epoch_header(), epoch_header(ch.token(), ch.local_epoch(), 0));
                assert!(!ch.peer_confirmed());
            }
            ch.close(at + Duration::from_secs(2));
        }
    }

    #[test]
    fn pixel3589_direct_header_crc_matches_original_on_all_bit_flips() {
        use crate::wire::{CRC_OFF, DST_OFF, SRC_OFF, TOKEN_OFF, epoch_crc};
        let reference = |frame: &[u8]| {
            if frame.len() < EPOCH_HDR_LEN { return None; }
            let be = |off: usize| u32::from_be_bytes(frame[off..off+4].try_into().unwrap());
            let h = crate::wire::Header { token: be(TOKEN_OFF), src: be(SRC_OFF), dst: be(DST_OFF) };
            (be(CRC_OFF) == epoch_crc(h.token, h.src, h.dst)).then_some(h)
        };
        for token in [0u32, 1, u32::MAX, 0x1234_5678] {
            for src in [0u32, 7, u32::MAX] {
                for dst in [0u32, 9, CONTROL_EPOCH_FLAG | 9] {
                    let hdr = epoch_header(token, src, dst);
                    assert_eq!(parse_epoch_header(&hdr), reference(&hdr));
                    for len in 0..EPOCH_HDR_LEN {
                        assert_eq!(parse_epoch_header(&hdr[..len]), reference(&hdr[..len]));
                    }
                    for bit in 0..EPOCH_HDR_LEN*8 {
                        let mut changed = hdr;
                        changed[bit/8] ^= 1 << (bit%8);
                        assert_eq!(parse_epoch_header(&changed), reference(&changed));
                    }
                }
            }
        }
    }
}
'''
p = root / "channel.rs"
if "mod pixel3589_epoch_energy_tests" in pending[p]:
    raise SystemExit("3589 already applied")
pending[p] += tests
for p, s in pending.items():
    p.write_text(s)
    print("OBHODUS_314_EPOCH_ENERGY_SCOPE", p.relative_to(root))
print("OBHODUS_314_EPOCH_ENERGY_SOURCE PASS")
