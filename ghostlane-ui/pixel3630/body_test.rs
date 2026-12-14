
#[cfg(test)]
mod pixel3630 {
    use super::*;
    use crate::kcp::IKCP_CMD_PUSH;
    use std::hint::black_box;

    fn packet(len: usize, sn: u32, frg: u8) -> Vec<u8> {
        let mut p = vec![0u8; IKCP_OVERHEAD + len];
        p[..4].copy_from_slice(&Config::VP8CHANNEL_CONV.to_le_bytes());
        p[4] = IKCP_CMD_PUSH;
        p[5] = frg;
        p[6..8].copy_from_slice(&512u16.to_le_bytes());
        p[12..16].copy_from_slice(&sn.to_le_bytes());
        p[20..24].copy_from_slice(&(len as u32).to_le_bytes());
        for (i, b) in p[IKCP_OVERHEAD..].iter_mut().enumerate() {
            *b = (i as u8).wrapping_add(sn as u8);
        }
        p
    }

    fn same(a: &Session, b: &Session) {
        assert_eq!(a.bufptr, b.bufptr);
        assert_eq!(a.recvbuf, b.recvbuf);
        assert_eq!(a.stats(), b.stats());
        assert_eq!(a.kcp.queue_lens(), b.kcp.queue_lens());
        assert_eq!(a.kcp.buffered_bytes(), b.kcp.buffered_bytes());
        assert_eq!(a.kcp.needs_timed_flush(), b.kcp.needs_timed_flush());
        assert_eq!(a.output, b.output);
    }

    #[test]
    fn body_append_handles_full_window_fragments_reorder_and_remainders() {
        let at = Instant::now();
        for stream in [true, false] {
            let mut cfg = Config::vp8channel(128, 128);
            cfg.stream = stream;
            let (mut a, mut b) = (Session::new(cfg, at), Session::new(cfg, at));
            let (mut x, mut y) = (vec![7u8, 9], vec![7u8, 9]);
            let mut expected = x.clone();
            for batch in 0..8 {
                for i in 0..128 {
                    let sn = batch * 128 + (i ^ 1);
                    let len = [0, 7, 1376, 5, 1, 1200, 90, 512][sn as usize % 8];
                    let p = packet(len, sn, u8::from(!stream && sn % 2 == 0));
                    for s in [&mut a, &mut b] {
                        s.input(&p, at);
                        if sn % 11 == 0 { s.input(&p, at); }
                    }
                }
                for i in 0..128 {
                    let sn = batch * 128 + i;
                    let len = [0, 7, 1376, 5, 1, 1200, 90, 512][sn as usize % 8];
                    expected.extend_from_slice(&packet(len, sn, 0)[IKCP_OVERHEAD..]);
                }
                assert_eq!(a.kcp.queue_lens().3, 128);
                for i in 0..1024 {
                    let limit = [0, 3, 64, 4096, 1376, 1, 65536][i % 7];
                    let n = a.read_body(&mut x, limit);
                    assert_eq!(n, b.reference_body(&mut y, limit));
                    same(&a, &b);
                    if n.is_none() { break; }
                }
                assert_eq!(x, expected);
                assert_eq!(x, y);
                for s in [&mut a, &mut b] { s.update(at); }
                same(&a, &b);
                a.clear_output();
                b.clear_output();
            }
        }
    }

    // KCP packet input, ACK production and read, same payload in both
    // versions. Alternate execution order to reduce thermal/frequency bias.
    fn trial<const OLD: bool>(len: usize, paired: bool, split: bool) -> (u128, u64) {
        let at = Instant::now();
        let mut s = Session::new(Config::vp8channel_constrained(), at);
        let mut p = packet(len, 0, 0);
        let mut dst = Vec::with_capacity(len * 2);
        let mut sum = 0u64;
        let start = Instant::now();
        for i in 0..100_000u32 {
            let sn = i ^ u32::from(paired);
            p[12..16].copy_from_slice(&sn.to_le_bytes());
            p[IKCP_OVERHEAD] = sn as u8;
            s.input(black_box(&p), at);
            s.clear_output();
            if i & 1 == 0 { continue; }
            dst.clear();
            for j in 0..2 {
                let read = if OLD { Session::reference_body } else { Session::read_body };
                if split { assert_eq!(read(&mut s, &mut dst, 4), Some(4)); }
                let n = read(&mut s, &mut dst, len).unwrap();
                assert_eq!(n, if split { len - 4 } else { len });
                sum += u64::from(black_box(&dst)[j * len]);
            }
        }
        (start.elapsed().as_nanos(), sum)
    }

    #[test]
    #[ignore = "release microbenchmark"]
    fn body_receive_benchmark() {
        for (name, len, paired, split) in [
            ("stream", 1376, false, false), ("reordered", 1376, true, false),
            ("remainder", 1200, false, true), ("small", 64, false, false),
        ] {
            let (mut old, mut new) = (vec![], vec![]);
            for i in 0..10 {
                let a = || trial::<true>(len, paired, split);
                let b = || trial::<false>(len, paired, split);
                let (x, y) = if i % 2 == 0 { (a(), b()) } else {
                    let y = b();
                    (a(), y)
                };
                assert_eq!(x.1, y.1);
                if i > 0 { old.push(x.0); new.push(y.0); }
            }
            old.sort_unstable();
            new.sort_unstable();
            println!("OBHODUS_BODY workload={name} bytes={} old_ns={} new_ns={} n=9",
                100_000 * len, old[4], new[4]);
        }
    }
}
