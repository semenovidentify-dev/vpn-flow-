#!/usr/bin/env python3
"""327 native lab: allocate each outgoing VP9 RTP payload once at final size."""
from pathlib import Path
import subprocess
import sys
PIN = "b51b37cbe3cb19332cae0e3a7e1c57b81fa19546"
TARGET = "olc/olc-vp8channel/src/vp9.rs"
OLD = """            let mut pkt = vec![0u8; hdr_len];
            pkt.reserve(n);"""
NEW = """            // The final fragment length is known. Avoid allocating a tiny
            // header and immediately asking the allocator to grow it.
            // Initialize only the descriptor; append the payload once.
            let mut pkt = Vec::with_capacity(hdr_len + n);
            pkt.resize(hdr_len, 0);"""
ANCHOR = "    #[test]\n    fn the_payloader_announces_one_sized_layer_and_wraps_the_id() {"
TEST = """    #[test]
    fn pixel3621_vp9_fragment_capacity_matches_wire_and_state() {
        // Independent legacy reference, including its initial tiny buffer.
        fn legacy(id: u16, mtu: usize, mut rest: &[u8]) -> Vec<Vec<u8>> {
            let mut packets = Vec::new();
            if mtu <= 8 { return packets; }
            let mut first = true;
            while !rest.is_empty() {
                let hdr = if first { 8 } else { 3 };
                let n = rest.len().min(mtu - hdr);
                let mut pkt = vec![0u8; hdr];
                pkt.reserve(n);
                pkt[0] = 0x91 | if first { 0x0a } else { 0 }
                    | if n == rest.len() { 0x04 } else { 0 };
                pkt[1..3].copy_from_slice(&(0x8000 | id).to_be_bytes());
                if first { pkt[3..8].copy_from_slice(&[0x10, 0x01, 0x40, 0, 0xb4]); }
                pkt.extend_from_slice(&rest[..n]);
                packets.push(pkt);
                rest = &rest[n..];
                first = false;
            }
            packets
        }
        let mut p = Payloader::with_picture_id(0x7ffe);
        for mtu in [0usize, 8, 9, 64, 1188, 1400] {
            for len in [0usize, 1, 3, 8, 9, 63, 64, 1180, 1181, 2365, 2366, 61440] {
                let sample: Vec<u8> = (0..len).map(|i| (i % 251) as u8).collect();
                let id = p.picture_id();
                let want = legacy(id, mtu, &sample);
                let got = p.payload(mtu, &sample);
                assert_eq!(got, want, "mtu={mtu} len={len}");
                assert_eq!(p.picture_id(), if want.is_empty() { id } else { (id + 1) & 0x7fff });
                for packet in &got {
                    assert!(packet.capacity() >= packet.len());
                    assert!(packet.len() <= mtu);
                }
            }
        }
    }

"""
def patch(source):
    assert "fn payload_each(" in source, "apply after 3520"
    assert source.count(OLD) == 1 and source.count(ANCHOR) == 1
    return source.replace(OLD, NEW, 1).replace(ANCHOR, TEST + ANCHOR, 1)

if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.flags.optimize:
        raise SystemExit("expected disposable pinned tree with assertions")
    root = Path(sys.argv[1]).resolve()
    assert subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip() == PIN
    p = root / TARGET
    p.write_text(patch(p.read_text()))
    print("OBHODUS_327_VP9_FRAGMENT_SOURCE PASS")
