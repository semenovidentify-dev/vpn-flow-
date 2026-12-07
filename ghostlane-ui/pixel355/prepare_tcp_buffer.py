#!/usr/bin/env python3
"""Defer ICE-TCP send buffer compaction until space is actually needed."""
from pathlib import Path
import sys
p = Path(sys.argv[1]) / "olc/olc-rtc/src/icetcp.rs"
s = p.read_text()
def edit(old, new):
    global s
    if s.count(old) != 1:
        raise SystemExit(f"Unexpected ICE-TCP anchor: {old[:100]!r}")
    s = s.replace(old, new, 1)
edit("""            self.out.extend_from_slice(&header);
            self.out.extend_from_slice(data);
            return true;
""", """            // The logical pending bound is unchanged. Reclaim a consumed
            // prefix only when an append would exceed the physical bound.
            if self.out.len() + FRAME_HEADER + data.len() > OUT_PENDING_MAX {
                self.out.drain(..self.out_at);
                self.out_at = 0;
            }
            self.out.extend_from_slice(&header);
            self.out.extend_from_slice(data);
            return true;
""")
edit("""    fn flush(&mut self) {
        while self.pending() > 0 {
            match self.stream.try_write(&self.out[self.out_at..]) {
""", """    fn flush(&mut self) {
        self.flush_with(|stream, bytes| stream.try_write(bytes));
    }

    fn flush_with(&mut self, mut write: impl FnMut(&TcpStream, &[u8]) -> io::Result<usize>) {
        while self.pending() > 0 {
            match write(&self.stream, &self.out[self.out_at..]) {
""")
edit("""                    // What went is given up now, so the buffer's length
                    // stays the bytes that wait.
                    self.out.drain(..self.out_at);
                    self.out_at = 0;
                    return;
""", """                    // Keep the consumed prefix until an append needs
                    // space. Repeated short writes do not move the tail.
                    return;
""")
edit("""    /// Packets go out framed, to the connection of their two addresses
""", """    #[tokio::test]
    async fn pixel355_short_writes_preserve_bytes_without_repeated_compaction() {
        let (a, _far) = tcp_pair().await;
        let mut conns = Conns::default();
        let (local, remote) = conns.add(a).unwrap();
        let c = &mut conns.list[0];
        let now = Instant::now();
        let first = vec![7u8; MAX_FRAME];
        let second = vec![8u8; MAX_FRAME];
        let third = vec![9u8; 64];
        let original = framed(&[&first, &second]);
        assert_eq!(original.len(), OUT_PENDING_MAX);
        c.out = original.clone();
        c.stalled = Some(now);
        let mut wire = Vec::new();
        let mut avoided = 0usize;
        for _ in 0..128 {
            let mut once = false;
            c.flush_with(|_, bytes| {
                if std::mem::replace(&mut once, true) {
                    Err(io::Error::from(io::ErrorKind::WouldBlock))
                } else {
                    wire.push(bytes[0]);
                    Ok(1)
                }
            });
            avoided += c.pending();
        }
        assert_eq!(c.out_at, 128);
        assert_eq!(c.out.len(), OUT_PENDING_MAX);
        assert_eq!(c.pending(), OUT_PENDING_MAX - 128);
        assert_eq!(c.stalled, Some(now));
        // A refused append must not modify the pending buffer.
        assert!(!c.send(&[0u8; 128], now));
        assert_eq!(c.out_at, 128);
        assert_eq!(c.out, original);
        // This append fits logically, but requires one compaction.
        assert!(c.send(&third, now));
        assert_eq!(c.out_at, 0);
        assert!(c.out.len() <= OUT_PENDING_MAX);
        assert_eq!(c.stalled, Some(now));
        c.flush_with(|_, bytes| {
            wire.extend_from_slice(bytes);
            Ok(bytes.len())
        });
        assert_eq!(wire, framed(&[&first, &second, &third]));
        assert_eq!(c.pending(), 0);
        assert_eq!(c.out.capacity(), 0);
        assert_eq!(c.stalled, None);
        assert!(!conns.held_back(now));
        assert_eq!(conns.find(local, remote), Some(0));
        println!("TCP_SHORT_WRITES rounds=128 baseline_tail_bytes_moved={avoided} candidate_tail_bytes_moved_at_append={}", OUT_PENDING_MAX - 128);
    }

    #[tokio::test]
    async fn pixel355_partial_buffer_is_released_on_error_or_eof() {
        let (a, _far) = tcp_pair().await;
        let mut conns = Conns::default();
        conns.add(a).unwrap();
        let c = &mut conns.list[0];
        for eof in [false, true] {
            c.lost = None;
            c.out = vec![1; 16];
            c.out_at = 4;
            c.stalled = Some(Instant::now());
            c.flush_with(|_, bytes| {
                assert_eq!(bytes.len(), 12);
                if eof { Ok(0) } else { Err(io::Error::from(io::ErrorKind::BrokenPipe)) }
            });
            assert!(c.lost.is_some());
            assert_eq!(c.pending(), 0);
            assert_eq!(c.out.capacity(), 0);
            assert_eq!(c.stalled, None);
        }
    }

    /// Packets go out framed, to the connection of their two addresses
""")
p.write_text(s)
