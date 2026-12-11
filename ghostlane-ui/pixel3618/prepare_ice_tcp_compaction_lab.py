#!/usr/bin/env python3
"""324 source-only ICE-TCP lab. Not wired to preview or native cache."""
from pathlib import Path
import subprocess
import sys

PIN = "b51b37cbe3cb19332cae0e3a7e1c57b81fa19546"
TARGET = "olc/olc-rtc/src/icetcp.rs"
OLD = '''        if self.start > 0 {
            self.buf.copy_within(self.start..self.end, 0);
            self.end -= self.start;
            self.start = 0;
        }
        &mut self.buf[self.end..]'''
NEW = '''        // Reset a completely consumed buffer without a memmove. If a
        // partial frame remains, use the existing tail first; compact only
        // when the tail cannot hold the next missing bytes of this frame.
        // Never return empty space for an incomplete valid frame.
        if self.start == self.end {
            self.start = 0;
            self.end = 0;
        } else if self.start > 0 {
            let have = self.end - self.start;
            let missing = if have < FRAME_HEADER {
                FRAME_HEADER - have
            } else {
                let len = usize::from(u16::from_be_bytes([
                    self.buf[self.start],
                    self.buf[self.start + 1],
                ]));
                (FRAME_HEADER + len.min(MAX_FRAME)).saturating_sub(have)
            };
            if self.buf.len() - self.end < missing.max(1) {
                self.buf.copy_within(self.start..self.end, 0);
                self.end -= self.start;
                self.start = 0;
            }
        }
        &mut self.buf[self.end..]'''

TEST = '''
    #[test]
    fn pixel3618_deframer_matches_eager_compaction_across_chunking() {
        let mut state = 0x1234_5678u32;
        let mut packets = Vec::new();
        for i in 0..96 {
            state = state.wrapping_mul(1664525).wrapping_add(1013904223);
            let len = match i % 9 {
                0 => 0,
                1 => MAX_FRAME,
                _ => (state as usize % 1500) + 1,
            };
            packets.push(vec![i as u8; len]);
        }
        let refs: Vec<&[u8]> = packets.iter().map(Vec::as_slice).collect();
        let bytes = framed(&refs);
        let expected: Vec<Vec<u8>> = packets.into_iter().filter(|p| !p.is_empty()).collect();
        for step in [1, 2, 3, 17, 127, 1200, 1499, 4096, READ_BUF, usize::MAX] {
            assert_eq!(deframe(&bytes, step).unwrap(), expected, "step {step}");
        }
    }

    #[test]
    fn pixel3618_partial_frame_uses_tail_and_compacts_when_needed() {
        let mut de = Deframer::new();
        // One complete 3-byte payload, then part of the following header.
        de.space()[..6].copy_from_slice(&[0, 3, 1, 2, 3, 0]);
        de.filled(6);
        assert_eq!(de.next_frame().unwrap(), Some(&[1, 2, 3][..]));
        assert_eq!(de.next_frame().unwrap(), None);
        assert_eq!(de.space().len(), READ_BUF - 6);
        assert_eq!((de.start, de.end), (5, 6));
        // A read may return WouldBlock after space() without filling it.
        // Repeated readiness notifications must preserve the partial header.
        for _ in 0..16 {
            assert_eq!(de.space().len(), READ_BUF - 6);
            assert_eq!((de.start, de.end), (5, 6));
            assert!(!de.has_frame());
            assert_eq!(de.next_frame().unwrap(), None);
        }
        // Complete the one-byte payload's header without compaction.
        de.space()[0] = 0x01;
        de.filled(1);
        assert_eq!(de.next_frame().unwrap(), None);
        de.space()[0] = 9;
        de.filled(1);
        assert_eq!(de.next_frame().unwrap(), Some(&[9][..]));
        assert_eq!(de.space().len(), READ_BUF);
        let mut big = Deframer::new();
        big.space()[..5].copy_from_slice(&[0, 1, 7, 0x20, 0x00]);
        big.filled(5);
        assert_eq!(big.next_frame().unwrap(), Some(&[7][..]));
        assert_eq!(big.next_frame().unwrap(), None);
        assert_eq!(big.space().len(), MAX_FRAME);
        assert_eq!((big.start, big.end), (0, 2));
        for _ in 0..16 {
            assert_eq!(big.space().len(), MAX_FRAME);
            assert_eq!((big.start, big.end), (0, 2));
            assert!(!big.has_frame());
        }
        big.space().fill(42);
        big.filled(MAX_FRAME);
        assert!(big.has_frame());
        assert_eq!(big.next_frame().unwrap(), Some(&vec![42u8; MAX_FRAME][..]));
        assert_eq!(big.space().len(), READ_BUF);

        // A consumed frame followed by a malformed length must still stop
        // the connection at the same boundary, not consume the next bytes.
        let mut bad = Deframer::new();
        bad.space()[..5].copy_from_slice(&[0, 1, 7, 0x20, 0x01]);
        bad.filled(5);
        assert_eq!(bad.next_frame().unwrap(), Some(&[7][..]));
        assert!(bad.has_frame());
        assert_eq!(bad.next_frame(), Err(Oversize(MAX_FRAME + 1)));
        assert_eq!(bad.next_frame(), Err(Oversize(MAX_FRAME + 1)));
    }

'''
ANCHOR = '    #[test]\n    fn the_modes_take_gos_words() {'

def patch(s):
    if s.count(OLD) != 1 or s.count(ANCHOR) != 1:
        raise ValueError("unexpected ICE-TCP source or already patched")
    return s.replace(OLD, NEW, 1).replace(ANCHOR, TEST + ANCHOR, 1)

def main():
    if sys.argv[1] == "--self-test":
        fixture = OLD + "\n" + ANCHOR
        assert patch(fixture) == NEW + "\n" + TEST + ANCHOR
        print("OBHODUS_324_ICE_TCP_SOURCE_FIXTURE PASS")
        return
    root = Path(sys.argv[1]).resolve()
    pin = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    if pin != PIN:
        raise SystemExit("wrong core pin")
    p = root / TARGET
    p.write_text(patch(p.read_text()))
    print("OBHODUS_324_ICE_TCP_SOURCE_CANDIDATE", TARGET)

if __name__ == "__main__":
    if sys.flags.optimize:
        raise SystemExit("assertions required")
    main()
