#!/usr/bin/env python3
"""328: reuse the already held RTP buffer for a replacement within its normal bound."""
from pathlib import Path
import hashlib
import sys
TARGET = "olc/olc-vp8channel/src/rtp_reader.rs"
BASE_SHA = "ed184e13a6875c3f93198cebb929bcc3489faae8e80f49aabd8f979838b7fd70"
BEGIN = "        let mut pkt = self.free.pop().unwrap_or_default();\n"
END = "        let aged = self\n"
SEARCH = """        let next = self.next_seq;
        let ahead = |s: u16| s.wrapping_sub(next);
        let place = self
            .pkts
            .binary_search_by_key(&ahead(seq), |p| ahead(p.seq));
"""
TEST = """    #[test]
    fn pixel3626_replacement_reuses_held_buffer_and_keeps_latest_packet() {
        let t = Instant::now();
        let mut b = ReorderBuffer::new();
        let mut got = Vec::new();
        let mut deliver = |p: &Received| got.push(p.clone());
        b.push(65534, false, 96, &[1], t, &mut deliver);
        b.push(0, false, 96, &[2; 1200], t, &mut deliver);
        let ptr = b.pkts[0].payload.as_ptr();
        let capacity = b.payload_capacity;
        let free = b.free.len();
        for i in 0..1000 {
            let bytes = vec![i as u8; 1000 + i % 500];
            b.push(0, i == 999, 98, &bytes, t, &mut deliver);
            assert_eq!(b.pkts[0].payload.as_ptr(), ptr);
            assert_eq!(b.payload_capacity, capacity);
            assert_eq!(b.free.len(), free);
        }
        b.push(65535, false, 96, &[3], t, &mut deliver);
        assert_eq!(got.len(), 3);
        assert_eq!((got[2].seq, got[2].marker, got[2].payload_type), (0, true, 98));
        assert_eq!(got[2].payload, vec![999u16 as u8; 1499]);
        assert!(b.pkts.is_empty());
    }

    #[test]
    fn pixel3626_reorder_matches_original_across_duplicate_gap_and_wrap() {
        let start = Instant::now();
        let mut a = ReorderBuffer::new();
        let mut b = ReorderBuffer::new();
        let mut seed = 0x3626u32;
        for i in 0..20_000u64 {
            seed = seed.wrapping_mul(1664525).wrapping_add(1013904223);
            let seq = (65500u64 + i / 3).wrapping_add(u64::from(seed % 13)) as u16;
            let len = match seed % 7 { 0 => 0, 1 => 1200, 2 => 2048, 3 => 2055, _ => (seed % 1400) as usize };
            let data = vec![(seed >> 8) as u8; len];
            let t = start + Duration::from_millis(i * 7);
            let mut x = Vec::new();
            let mut y = Vec::new();
            a.push(seq, seed & 16 != 0, 96, &data, t, &mut |p| x.push(p.clone()));
            b.pixel3626_original_push(seq, seed & 16 != 0, 96, &data, t, &mut |p| y.push(p.clone()));
            assert_eq!(x, y, "delivery {i}");
            assert_eq!(a.pkts, b.pkts, "held packets {i}");
            assert_eq!((a.next_seq, a.started, a.gap_since), (b.next_seq, b.started, b.gap_since));
            assert_eq!(a.payload_capacity, a.pkts.iter().chain(&a.free).map(|p| p.payload.capacity()).sum::<usize>());
        }
    }

"""
def apply(root):
    p = Path(root) / TARGET
    raw = p.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == BASE_SHA
    s = raw.decode()
    # Copy the exact old method as an independent test reference.
    first = s.index("    pub fn push(\n")
    last = s.index("\n    fn drain(", first)
    old = s[first:last]
    assert old.count(BEGIN) == old.count(END) == old.count(SEARCH) == 1
    i,j = old.index(BEGIN),old.index(END)
    original = old[i:j]
    pooled = original.replace(SEARCH, "", 1)
    # Only normal bounded buffers that already fit the replacement are
    # reused; oversize and growing packets use the original path.
    new = SEARCH + """        let reused = if let Ok(i) = place {
            let held = &mut self.pkts[i];
            if held.payload.capacity() <= MAX_RETAINED_PAYLOAD
                && held.payload.capacity() >= payload.len()
            {
                held.marker = marker;
                held.payload_type = payload_type;
                held.payload.clear();
                held.payload.extend_from_slice(payload);
                true
            } else {
                false
            }
        } else {
            false
        };
        if !reused {
""" + "".join("    "+line if line.strip() else line for line in pooled.splitlines(keepends=True)) + "        }\n"
    modified = old[:i] + new + old[j:]
    reference = "    #[cfg(test)]\n" + old.replace("pub fn push(", "fn pixel3626_original_push(", 1)
    s = s[:first] + modified + "\n" + reference + s[last:]
    marker = "    #[test]\n    fn the_reorder_buffer_waits_for_a_gap_then_gives_it_up() {"
    assert s.count(marker) == 1
    benchmark = """    #[test]
    #[ignore]
    fn pixel3626_rtp_reuse_microbench() {
        use std::hint::black_box;
        type Push = fn(&mut ReorderBuffer, u16, bool, u8, &[u8], Instant, &mut dyn FnMut(&Received));
        let payload = [0x5au8; 1200];
        let count = 100_000usize;
        for (name, duplicates) in [("held_duplicate", true), ("ordered", false)] {
            let run = |push: Push| {
                let mut b = ReorderBuffer::new();
                let t = Instant::now();
                let mut checksum = 0u64;
                let mut n = 0usize;
                let mut delivered = |p: &Received| {
                    checksum = checksum.wrapping_add(u64::from(p.seq) + u64::from(p.payload[0]));
                    n += 1;
                };
                push(&mut b, 0, false, 96, &payload, t, &mut delivered);
                if duplicates {
                    push(&mut b, 2, false, 96, &payload, t, &mut delivered);
                }
                let start = Instant::now();
                for i in 0..count {
                    let seq = if duplicates { 2 } else { (i as u16).wrapping_add(1) };
                    push(&mut b, seq, false, 96, black_box(&payload), t, &mut delivered);
                }
                let elapsed = start.elapsed().as_nanos();
                if duplicates {
                    push(&mut b, 1, false, 96, &payload, t, &mut delivered);
                }
                (elapsed, black_box((checksum, n, b.next_seq(), b.held())))
            };
            let mut reference = Vec::new();
            let mut candidate = Vec::new();
            for i in 0..7 {
                let (a,b) = if i % 2 == 0 {
                    (run(ReorderBuffer::pixel3626_original_push), run(ReorderBuffer::push))
                } else {
                    let b = run(ReorderBuffer::push);
                    (run(ReorderBuffer::pixel3626_original_push), b)
                };
                assert_eq!(a.1, b.1);
                reference.push(a.0);
                candidate.push(b.0);
            }
            reference.sort_unstable();
            candidate.sort_unstable();
            println!("OBHODUS_RTP_BENCH workload={} iterations={} original_ns={} candidate_ns={}",
                name, count, reference[3], candidate[3]);
        }
    }

"""
    p.write_text(s.replace(marker, TEST + benchmark + marker, 1))
    print("OBHODUS_3626_SOURCE PASS")
if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.flags.optimize:
        raise SystemExit("use exact effective tree")
    apply(Path(sys.argv[1]).resolve())
