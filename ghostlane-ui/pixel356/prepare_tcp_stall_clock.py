#!/usr/bin/env python3
"""Experimental TCP-only stalled writer deadline; preserve mixed-mode polling."""
from pathlib import Path
import sys
root = Path(sys.argv[1]) / "olc/olc-rtc/src"
def edit(name, pairs):
    p = root / name
    s = p.read_text()
    for old, new in pairs:
        if s.count(old) != 1:
            raise SystemExit(f"Unexpected {name} anchor: {old[:100]!r}")
        s = s.replace(old, new, 1)
    p.write_text(s)

edit("icetcp.rs", [(
"""        self.list.iter().any(|c| {
            c.lost.is_none()
                && c.pending() > 0
                && c.stalled
                    .is_some_and(|since| now.saturating_duration_since(since) < STALL_MAX)
        })
    }

    /// Packets dropped so far""",
"""        self.stall_until(now).is_some()
    }

    /// The peer is held while any live pending socket is within its stall
    /// budget. A socket readiness event may end this wait earlier.
    pub(crate) fn stall_until(&self, now: Instant) -> Option<Instant> {
        self.list.iter()
            .filter(|c| c.lost.is_none() && c.pending() > 0)
            .filter_map(|c| c.stalled.map(|since| since + STALL_MAX))
            .filter(|deadline| *deadline > now)
            .max()
    }

    /// Packets dropped so far"""),(
"""    #[test]
    fn the_modes_take_gos_words() {""",
"""    #[tokio::test]
    async fn pixel356_stall_deadline_tracks_live_pending_connections() {
        let mut conns = Conns::default();
        let (a, _far_a) = tcp_pair().await;
        let (b, _far_b) = tcp_pair().await;
        conns.add(a).unwrap();
        conns.add(b).unwrap();
        let start = Instant::now();
        for (i, c) in conns.list.iter_mut().enumerate() {
            c.out = vec![1; 16];
            c.stalled = Some(start + Duration::from_millis(i as u64 * 100));
        }
        let now = start + Duration::from_millis(100);
        let first = start + STALL_MAX;
        let last = now + STALL_MAX;
        assert_eq!(conns.stall_until(now), Some(last));
        assert!(conns.held_back(first));
        assert!(!conns.held_back(last));
        conns.list[1].lost = Some("closed".into());
        assert_eq!(conns.stall_until(now), Some(first));
        conns.list[0].out_at = 16;
        assert_eq!(conns.stall_until(now), None);
        conns.list[0].out_at = 0;
        conns.list[0].stalled = None;
        assert_eq!(conns.stall_until(now), None);
    }

    #[test]
    fn the_modes_take_gos_words() {""")])

edit("peer.rs", [(
"""    kick: Notify,
    /// The driver took input""",
"""    kick: Notify,
    // Lifecycle changes must wake a stalled TCP-only driver without
    // waking it for every new media submission while it cannot pump.
    stall_kick: Notify,
    /// The driver took input"""),(
"""            kick: Notify::new(),
            progressed: Notify::new(),""",
"""            kick: Notify::new(),
            stall_kick: Notify::new(),
            progressed: Notify::new(),"""),(
"""            sh.kick.notify_one();
        });
        true
    }

    /// The transports this peer's ICE uses.""",
"""            sh.stall_kick.notify_one();
            sh.kick.notify_one();
        });
        true
    }

    /// The transports this peer's ICE uses."""),(
"""        self.sh.closing.store(true, Ordering::Release);
        self.sh.kick.notify_one();""",
"""        self.sh.closing.store(true, Ordering::Release);
        self.sh.stall_kick.notify_one();
        self.sh.kick.notify_one();"""),(
"""                lock(&sh.tcp_ready).push((stream, true));
                sh.kick.notify_one();""",
"""                lock(&sh.tcp_ready).push((stream, true));
                sh.stall_kick.notify_one();
                sh.kick.notify_one();"""),(
"""        self.sh.tcp_cut.store(true, Ordering::Release);
        self.sh.kick.notify_one();""",
"""        self.sh.tcp_cut.store(true, Ordering::Release);
        self.sh.stall_kick.notify_one();
        self.sh.kick.notify_one();"""),(
"""async fn drive(sh: Arc<Shared>, sock: UdpSocket, tx: mpsc::Sender<PeerEvent>) {""",
"""fn stall_wait_deadline(now: Instant, until: Instant, closing: Option<Instant>,
    tcp_only: bool, diagnostic: bool) -> Instant {
    let deadline = if tcp_only && !diagnostic {
        until
    } else {
        until.min(now + crate::icetcp::STALL_POLL)
    };
    closing.map_or(deadline, |close| deadline.min(close))
}

async fn drive(sh: Arc<Shared>, sock: UdpSocket, tx: mpsc::Sender<PeerEvent>) {"""),(
"""        if conns.held_back(now) {
            if !held {
                held = true;
                sh.tcp_stalls.fetch_add(1, Ordering::Relaxed);
            }
            tokio::select! {
                (i, what) = conns.ready(false) => {
                    let _ = conns.turn(i, what, |_, _, _| Ok::<(), String>(()));
                }
                () = tokio::time::sleep(crate::icetcp::STALL_POLL) => {}
            }
""",
"""        if let Some(until) = conns.stall_until(now) {
            if !held {
                held = true;
                sh.tcp_stalls.fetch_add(1, Ordering::Relaxed);
            }
            let deadline = stall_wait_deadline(now, until, drain_until,
                !sh.ice_mode.udp(), sh.rx_stats.is_some());
            tokio::select! {
                (i, what) = conns.ready(false) => {
                    let _ = conns.turn(i, what, |_, _, _| Ok::<(), String>(()));
                }
                () = sh.stall_kick.notified() => {}
                () = tokio::time::sleep_until(deadline.into()) => {}
            }
"""),(
"""    /// A relayed candidate ranks by its path to the TURN server""",
"""    #[test]
    fn pixel356_stall_clock_preserves_timeout_close_and_diagnostic_deadlines() {
        let now = Instant::now();
        let end = now + crate::icetcp::STALL_MAX;
        let poll = now + crate::icetcp::STALL_POLL;
        let close = now + Duration::from_millis(25);
        assert_eq!(stall_wait_deadline(now, end, None, true, false), end);
        assert_eq!(stall_wait_deadline(now, end, None, false, false), poll);
        assert_eq!(stall_wait_deadline(now, end, None, true, true), poll);
        assert_eq!(stall_wait_deadline(now, end, Some(close), true, false), close);
        assert_eq!(stall_wait_deadline(now, end, Some(close), false, false), close);
        assert_eq!(stall_wait_deadline(now, close, None, false, false), close);
    }

    /// A relayed candidate ranks by its path to the TURN server""")])
