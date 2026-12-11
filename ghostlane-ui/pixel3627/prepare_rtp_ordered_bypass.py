#!/usr/bin/env python3
"""328: bypass the reorder list only for the next packet with no outstanding gap."""
from pathlib import Path
import sys
TARGET = "olc/olc-vp8channel/src/rtp_reader.rs"
SEARCH = """        let next = self.next_seq;
        let ahead = |s: u16| s.wrapping_sub(next);
        let place = self
            .pkts
            .binary_search_by_key(&ahead(seq), |p| ahead(p.seq));
"""
REPLACEMENT = """        // With no outstanding gap, an exactly next packet needs no
        // sorting, insertion, or removal from the reorder list.
        let ordered = seq == self.next_seq && self.pkts.is_empty()
            && self.gap_since.is_none();
        let place = if ordered {
            Err(0)
        } else {
            let next = self.next_seq;
            let ahead = |s: u16| s.wrapping_sub(next);
            self.pkts.binary_search_by_key(&ahead(seq), |p| ahead(p.seq))
        };
"""
AFTER_COPY = """            pkt.payload.extend_from_slice(payload);
            match place {
"""
FAST = """            pkt.payload.extend_from_slice(payload);
            if ordered {
                self.next_seq = self.next_seq.wrapping_add(1);
                deliver(&pkt);
                self.recycle(pkt);
                self.trim();
                return;
            }
            match place {
"""
TEST = """    #[test]
    fn pixel3627_ordered_bypass_matches_original_and_never_grows_queue() {
        let start = Instant::now();
        let mut a = ReorderBuffer::new();
        let mut b = ReorderBuffer::new();
        let bytes = vec![0x42u8; 2055];
        for i in 0..70_000u32 {
            let seq = (65530u32 + i) as u16;
            let len = match i % 7 { 0 => 0, 1 => 2055, 2 => 2048, _ => 1200 };
            let now = start + Duration::from_millis(u64::from(i));
            let (mut x, mut y) = (Vec::new(), Vec::new());
            a.push(seq, i % 2 == 0, 96, &bytes[..len], now, &mut |p| x.push(p.clone()));
            b.pixel3626_original_push(seq, i % 2 == 0, 96, &bytes[..len], now, &mut |p| y.push(p.clone()));
            assert_eq!(x, y);
            assert_eq!(x.len(), 1);
            assert_eq!((a.next_seq, a.started, a.gap_since), (b.next_seq, b.started, b.gap_since));
            assert_eq!(a.pkts.capacity(), 0, "ordered packet entered queue");
            assert!(a.pkts.is_empty());
            assert_eq!(a.payload_capacity, a.free.iter().map(|p| p.payload.capacity()).sum::<usize>());
            assert!(a.held_bytes() <= b.held_bytes());
        }
        // A genuine gap still uses the reorder list and drains in order.
        let next = a.next_seq();
        let (mut x, mut y) = (Vec::new(), Vec::new());
        for seq in [next.wrapping_add(1), next] {
            a.push(seq, true, 96, &bytes[..1200], start, &mut |p| x.push(p.clone()));
            b.pixel3626_original_push(seq, true, 96, &bytes[..1200], start, &mut |p| y.push(p.clone()));
            assert_eq!(a.pkts, b.pkts);
        }
        assert_eq!(x, y);
        assert_eq!(a.next_seq(), b.next_seq());
        assert_eq!(a.gap_since, None);
    }

"""
def apply(root):
    p = Path(root) / TARGET
    s = p.read_text()
    assert s.count("fn pixel3626_original_push(") == 1
    assert s.count("fn pixel3626_rtp_reuse_microbench(") == 1
    start = s.index("    pub fn push(\n")
    end = s.index("    #[cfg(test)]\n    fn pixel3626_original_push(", start)
    body = s[start:end]
    assert body.count(SEARCH) == body.count(AFTER_COPY) == 1
    assert "let reused = if let Ok(i) = place" in body
    body = body.replace(SEARCH, REPLACEMENT, 1).replace(AFTER_COPY, FAST, 1)
    s = s[:start] + body + s[end:]
    marker = "    #[test]\n    fn pixel3626_replacement_reuses_held_buffer_and_keeps_latest_packet() {"
    assert s.count(marker) == 1
    p.write_text(s.replace(marker, TEST + marker, 1))
    print("OBHODUS_3627_ORDERED_SOURCE PASS")

if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.flags.optimize:
        raise SystemExit("use exact effective tree after 3626")
    apply(Path(sys.argv[1]).resolve())
