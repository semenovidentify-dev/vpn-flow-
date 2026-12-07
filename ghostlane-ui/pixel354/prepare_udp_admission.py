#!/usr/bin/env python3
"""Reserve UDP ingress queue capacity before copying an admitted datagram."""
from pathlib import Path
import sys

p = Path(sys.argv[1]) / "olc/olc-rtc/src/peer.rs"
s = p.read_text()

def edit(old, new):
    global s
    if s.count(old) != 1:
        raise SystemExit(f"Unexpected peer.rs anchor: {old[:100]!r}")
    s = s.replace(old, new, 1)

edit("""        let read = match got {
            Ok((n, from)) => {
                let at = Instant::now();
                counts.read.fetch_add(1, Ordering::Relaxed);
                Read::Datagram {
                    data: buf[..n].to_vec(),
                    from,
                    at,
                }
            }
""", """        match got {
            Ok((n, from)) => {
                let at = Instant::now();
                counts.read.fetch_add(1, Ordering::Relaxed);
                if !enqueue_datagram(&queue, &counts, || Read::Datagram {
                    data: buf[..n].to_vec(),
                    from,
                    at,
                }) {
                    return;
                }
            }
""")
edit("""        };
        match queue.try_send(read) {
            Ok(()) => {
                let depth = queue.max_capacity() - queue.capacity();
                counts.high.fetch_max(depth, Ordering::Relaxed);
            }
            Err(mpsc::error::TrySendError::Full(_)) => {
                counts.dropped.fetch_add(1, Ordering::Relaxed);
            }
            Err(mpsc::error::TrySendError::Closed(_)) => return,
        }
    }
}

/// Asks the kernel for""", """        }
    }
}

/// Same nonblocking admission and drop policy; only construct owned data
/// after reserving a slot. No await while the permit or borrowed buffer lives.
fn enqueue_datagram(
    queue: &mpsc::Sender<Read>,
    counts: &ReadCounts,
    make: impl FnOnce() -> Read,
) -> bool {
    match queue.try_reserve() {
        Ok(permit) => {
            permit.send(make());
            let depth = queue.max_capacity() - queue.capacity();
            counts.high.fetch_max(depth, Ordering::Relaxed);
            true
        }
        Err(mpsc::error::TrySendError::Full(_)) => {
            counts.dropped.fetch_add(1, Ordering::Relaxed);
            true
        }
        Err(mpsc::error::TrySendError::Closed(_)) => false,
    }
}

/// Asks the kernel for""")
edit("""    /// The socket's receive buffer is asked for""", """    #[test]
    fn pixel354_ingress_copies_only_admitted_datagrams() {
        let counts = ReadCounts::default();
        let (queue, mut rx) = mpsc::channel(4);
        let from: SocketAddr = "127.0.0.1:1234".parse().unwrap();
        let at = Instant::now();
        let mut copies = 0;
        for i in 0..10u8 {
            assert!(enqueue_datagram(&queue, &counts, || {
                copies += 1;
                Read::Datagram { data: vec![i; 1200], from, at }
            }));
        }
        assert_eq!(copies, 4);
        assert_eq!(counts.dropped.load(Ordering::Relaxed), 6);
        assert_eq!(counts.high.load(Ordering::Relaxed), 4);
        for i in 0..4u8 {
            let Read::Datagram { data, from: sender, at: stamp } = rx.try_recv().unwrap()
                else { panic!("expected datagram") };
            assert_eq!(data, vec![i; 1200]);
            assert_eq!(sender, from);
            assert_eq!(stamp, at);
        }
        assert!(enqueue_datagram(&queue, &counts, || {
            copies += 1;
            Read::Datagram { data: vec![42], from, at }
        }));
        assert_eq!(copies, 5);
        drop(rx);
        assert!(!enqueue_datagram(&queue, &counts, || panic!("closed queue must not copy")));
        assert_eq!(counts.dropped.load(Ordering::Relaxed), 6);
        println!("UDP_ADMISSION offered=10 admitted=4 copies=4 dropped=6");
    }

    /// The socket's receive buffer is asked for""")
p.write_text(s)
