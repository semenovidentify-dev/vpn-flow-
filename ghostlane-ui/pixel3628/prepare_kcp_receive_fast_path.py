#!/usr/bin/env python3
"""329: move in-order KCP segments straight to the receive queue."""
import hashlib
from pathlib import Path
import sys
TARGET = "olc/olc-kcp/src/kcp.rs"
BASE_SHA = "6b400572e247e154a18bd18d19ca4eb674bee070ca010ee8368c66f7e086edac"
ANCHOR = """            self.rcv_buf.insert(offset, seg);
"""
FAST = """            // No outstanding reorder slots and the next sequence is ready:
            // equivalent to insert(0) followed immediately by move_rcv_buf.
            if offset == 0 && self.rcv_buf.slots.is_empty()
                && self.rcv_queue.len() < self.rcv_wnd as usize
            {
                self.rcv_queue.push_back(seg);
                self.rcv_nxt = self.rcv_nxt.wrapping_add(1);
                return false;
            }
            self.rcv_buf.insert(offset, seg);
"""
TESTS = """
#[cfg(test)]
mod pixel3628_receive_tests {
    use super::*;
    fn state(k: &Kcp) -> (u32, usize, usize, usize, usize, u32) {
        (k.rcv_nxt, k.rcv_queue.len(), k.rcv_buf.len(), k.rcv_buf.slots.len(),
         k.pool.in_use(), k.probe)
    }
    fn same(a: &Kcp, b: &Kcp) {
        assert_eq!(state(a), state(b));
        assert_eq!(a.peek_size(), b.peek_size());
        for (x,y) in a.rcv_queue.iter().zip(&b.rcv_queue) {
            assert_eq!((x.sn, x.frg, x.conv, x.cmd, &x.data), (y.sn, y.frg, y.conv, y.cmd, &y.data));
        }
        for (x,y) in a.rcv_buf.slots.iter().zip(&b.rcv_buf.slots) {
            match (x,y) {
                (Some(x),Some(y)) => assert_eq!((x.sn,x.frg,&x.data),(y.sn,y.frg,&y.data)),
                (None,None) => {},
                _ => panic!("slot occupancy changed"),
            }
        }
        assert_eq!(a.pool.free_bytes(), b.pool.free_bytes());
        assert_eq!(a.pool.peak_in_use(), b.pool.peak_in_use());
    }
    fn read_pair(a: &mut Kcp, b: &mut Kcp) {
        let (mut x,mut y) = ([0u8; 8192], [0u8; 8192]);
        let n = a.recv(&mut x);
        let m = b.recv(&mut y);
        assert_eq!(n,m);
        if n >= 0 { assert_eq!(&x[..n as usize], &y[..n as usize]); }
        same(a,b);
    }

    #[test]
    fn pixel3628_ordered_receive_never_allocates_reorder_slots() {
        let (mut a, mut b) = (Kcp::new(1),Kcp::new(1));
        a.rcv_nxt = u32::MAX - 5;
        b.rcv_nxt = a.rcv_nxt;
        for i in 0..70_000u32 {
            let sn = (u32::MAX - 5).wrapping_add(i);
            let payload = [i as u8; 1200];
            assert_eq!(a.parse_data(sn,0,&payload), b.pixel3628_original_parse_data(sn,0,&payload));
            same(&a,&b);
            assert_eq!(a.rcv_buf.slots.capacity(),0);
            read_pair(&mut a,&mut b);
        }
    }

    #[test]
    fn pixel3628_receive_reference_matches_gaps_duplicates_and_full_window() {
        for base in [0u32, u32::MAX - 12] {
            let (mut a, mut b) = (Kcp::new(1), Kcp::new(1));
            for k in [&mut a,&mut b] {
                k.rcv_nxt = base;
                k.rcv_wnd = 8;
            }
            // Fill the read queue; buffer the next segment, then a later
            // segment and a duplicate. Opening the window must behave as before.
            for off in [0,1,2,3,4,5,6,7,8,10,10,9,16,7] {
                let sn = base.wrapping_add(off);
                let payload = [off as u8; 1200];
                assert_eq!(a.parse_data(sn,0,&payload), b.pixel3628_original_parse_data(sn,0,&payload));
                same(&a,&b);
            }
            for _ in 0..16 { read_pair(&mut a,&mut b); }
            let mut rng = 3628u32;
            for i in 0..40_000u32 {
                rng = rng.wrapping_mul(1664525).wrapping_add(1013904223);
                let delta = if i % 3 == 0 { 0 } else { (rng % 13).wrapping_sub(2) };
                let sn = a.rcv_nxt.wrapping_add(delta);
                let payload = [rng as u8; 1200];
                let len = if i % 19 == 0 { 0 } else { (rng % 1200 + 1) as usize };
                assert_eq!(a.parse_data(sn,0,&payload[..len]), b.pixel3628_original_parse_data(sn,0,&payload[..len]));
                same(&a,&b);
                if rng & 3 != 0 { read_pair(&mut a,&mut b); }
            }
        }
    }

    #[test]
    #[ignore]
    fn pixel3628_receive_microbench() {
        use std::{hint::black_box,time::Instant};
        type Parse = fn(&mut Kcp,u32,u8,&[u8])->bool;
        let payload = [0x5au8;1200];
        let count = 100_000u32;
        // Parse plus the actual read, including the pooled buffer lifecycle.
        for (label,gaps) in [("ordered",false),("paired_reorder",true)] {
            let run = |parse: Parse| {
                let mut k=Kcp::new(1);
                let mut dst=[0u8;1200];
                let mut sum=0u64;
                let start=Instant::now();
                for i in 0..count {
                    let sn=if gaps {i ^ 1} else {i};
                    assert!(!parse(&mut k,sn,0,black_box(&payload)));
                    while k.recv(&mut dst)>=0 {
                        sum=sum.wrapping_add(u64::from(black_box(dst[0])));
                    }
                }
                (start.elapsed().as_nanos(),black_box((sum,k.rcv_nxt,k.pool.in_use())))
            };
            let (mut orig,mut fast)=(Vec::new(),Vec::new());
            for i in 0..7 {
                let (a,b)=if i%2==0 {
                    (run(Kcp::pixel3628_original_parse_data),run(Kcp::parse_data))
                } else {
                    let b=run(Kcp::parse_data);
                    (run(Kcp::pixel3628_original_parse_data),b)
                };
                assert_eq!(a.1,b.1);
                assert_eq!(a.1,(u64::from(count)*90,count,0));
                orig.push(a.0);fast.push(b.0);
            }
            orig.sort_unstable();fast.sort_unstable();
            println!("OBHODUS_KCP_RX_BENCH workload={} iterations={} original_ns={} candidate_ns={}",label,count,orig[3],fast[3]);
        }
    }
}
"""
def apply(root):
    p=Path(root)/TARGET
    raw=p.read_bytes()
    assert hashlib.sha256(raw).hexdigest()==BASE_SHA
    s=raw.decode()
    start=s.index("    fn parse_data(")
    end=s.index("\n    /// ",start)
    original=s[start:end]
    assert original.count(ANCHOR)==1
    assert "self.move_rcv_buf();" in original
    reference="    #[cfg(test)]\n"+original.replace("fn parse_data(","fn pixel3628_original_parse_data(",1)
    p.write_text(s[:start]+original.replace(ANCHOR,FAST,1)+"\n"+reference+s[end:]+TESTS)
    print("OBHODUS_3628_SOURCE PASS")
if __name__=="__main__":
    if len(sys.argv)!=2 or sys.flags.optimize:
        raise SystemExit("use exact reconstructed tree")
    apply(Path(sys.argv[1]).resolve())
