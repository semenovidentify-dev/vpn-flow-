#!/usr/bin/env python3
"""Conservative VP9 client idle-clock candidate; apply to exact V35.2 stack."""
from pathlib import Path
import sys

root = Path(sys.argv[1]) / "olc/olc-vp8channel/src"

def edit(name, changes):
    p = root / name
    s = p.read_text()
    for old, new in changes:
        if s.count(old) != 1:
            raise SystemExit(f"Unexpected {name} anchor: {old[:100]!r}")
        s = s.replace(old, new, 1)
    p.write_text(s)

edit("lane.rs", [(
    "    /// `flush`: this tick's data; whether a sample went out.\n",
    """    /// Conservative: no queue, recovery, rate cap or epoch transition to service.
    pub(crate) fn quiet_for_idle_clock(&self, plane: &Plane) -> bool {
        self.seen == plane.rt.as_ref().map(|rt| rt.id)
            && plane.rt.is_some()
            && self.pending.is_none()
            && self.ack_pending.is_none()
            && !self.ack_retry
            && self.push_since == 0
            && self.dark_since == 0
            && self.pace.rate == 0.0
            && !self.pace.held
            && self.frames.limit == 0
            && !self.frames.rate_kept
            && !self.held_back
    }

    /// `flush`: this tick's data; whether a sample went out.
""")])

edit("writer.rs", [(
    "    /// One tick of `writerLoop`.\n",
    """    /// Number of empty ticks strictly before either existing keepalive deadline.
    pub(crate) fn idle_skip_ticks(&self, data: &Plane, control: &Plane,
        datagram_empty: bool, keyframe_wanted: bool) -> u32 {
        if keyframe_wanted || !datagram_empty || self.pending_control.is_some()
            || self.pending_datagram.is_some() || !control.out.is_empty()
            || control.rt.is_none() || !data.out.is_empty()
            || data.acks.as_ref().is_some_and(|q| !q.is_empty())
            || !self.data.quiet_for_idle_clock(data) {
            return 0;
        }
        let due = (self.keepalive_every - self.idle_ticks)
            .min(self.force_keepalive_every - self.ticks_since_keepalive);
        u32::try_from((due - 1).max(0)).unwrap_or(0)
    }

    /// Account only elapsed, known-empty slots; never skip a due carrier write.
    pub(crate) fn advance_idle_ticks(&mut self, n: u32) {
        self.idle_ticks += i64::from(n);
        self.ticks_since_keepalive += i64::from(n);
    }

    /// One tick of `writerLoop`.
""")])

edit("channel.rs", [(
    "    /// One writer tick (`writerLoop`): `write` is the track's\n",
    """    pub(crate) fn idle_skip_ticks(&self) -> u32 {
        if self.closed || !self.peer_confirmed || self.link_unhealthy {
            return 0;
        }
        self.writer.idle_skip_ticks(&self.data, &self.control,
            self.datagram.is_empty(), self.keyframe_wanted)
    }

    pub(crate) fn advance_idle_ticks(&mut self, n: u32) {
        self.writer.advance_idle_ticks(n);
    }

    /// One writer tick (`writerLoop`): `write` is the track's
""")])

edit("transport.rs", [
    ("    kcp_parked: AtomicBool,\n", """    kcp_parked: AtomicBool,
    writer_parked: AtomicBool,
    coalesce_idle: bool,
    #[cfg(test)]
    frame_ticks: std::sync::atomic::AtomicUsize,
"""),
    ("""    pub fn start_with(
        mut ch: Channel,
        cfg: &Config,
        stream: Arc<dyn Stream>,
    ) -> (Self, mpsc::Receiver<Event>, JoinHandle<()>) {
        ch.connect(now());
""", """    pub fn start_with(
        ch: Channel,
        cfg: &Config,
        stream: Arc<dyn Stream>,
    ) -> (Self, mpsc::Receiver<Event>, JoinHandle<()>) {
        let coalesce = cfg.constrained && cfg.carrier == crate::channel::Carrier::Vp9;
        Self::start_with_idle_mode(ch, cfg, stream, coalesce)
    }

    fn start_with_idle_mode(
        mut ch: Channel,
        cfg: &Config,
        stream: Arc<dyn Stream>,
        coalesce_idle: bool,
    ) -> (Self, mpsc::Receiver<Event>, JoinHandle<()>) {
        ch.connect(now());
"""),
    ("            kcp_parked: AtomicBool::new(false),\n", """            kcp_parked: AtomicBool::new(false),
            writer_parked: AtomicBool::new(false),
            coalesce_idle,
            #[cfg(test)]
            frame_ticks: std::sync::atomic::AtomicUsize::new(0),
"""),
    ("""        if self.inner.kcp_parked.load(Ordering::Relaxed) && timed_work(&c) {
            self.inner.kcp_parked.store(false, Ordering::Relaxed);
            self.inner.wake.notify_one();
        }
""", """        let kcp_parked = self.inner.kcp_parked.load(Ordering::Relaxed);
        let writer_parked = self.inner.writer_parked.load(Ordering::Relaxed);
        if kcp_parked || writer_parked {
            let timed = timed_work(&c);
            let wake_kcp = kcp_parked && timed;
            let wake_writer = writer_parked && (timed || c.idle_skip_ticks() == 0);
            if wake_kcp {
                self.inner.kcp_parked.store(false, Ordering::Relaxed);
            }
            if wake_writer {
                self.inner.writer_parked.store(false, Ordering::Relaxed);
            }
            if wake_kcp || wake_writer {
                self.inner.wake.notify_one();
            }
        }
"""),
    ("        self.core().send_datagram(data)\n", "        self.with_channel(|c| c.send_datagram(data))\n"),
    ("        self.core().notify_link_health(unhealthy);\n", "        self.with_channel(|c| c.notify_link_health(unhealthy));\n"),
    ("        self.core().request_keyframe();\n", "        self.with_channel(Channel::request_keyframe);\n"),
    ("""    let mut ticker = tokio::time::interval(inner.frame_interval);
    ticker.set_missed_tick_behavior(MissedTickBehavior::Skip);
    loop {
""", """    let mut ticker = tokio::time::interval(inner.frame_interval);
    ticker.set_missed_tick_behavior(MissedTickBehavior::Skip);
    // Keep the original frame grid. Only known-empty slots are coalesced.
    let mut next_frame = tokio::time::Instant::now();
    let mut skipped = 0u32;
    loop {
"""),
    ("""            let next = if timed_work(&c) { c.update(now()) } else { None };
            inner.kcp_parked.store(next.is_none(), Ordering::Relaxed);
""", """            // A KCP/lifecycle/datagram wake may interrupt the idle reservation.
            // Account elapsed slots only, restore the next original frame slot.
            if skipped != 0 {
                let elapsed = elapsed_idle_slots(next_frame, tokio::time::Instant::now(),
                    inner.frame_interval, skipped);
                c.advance_idle_ticks(elapsed);
                next_frame += inner.frame_interval * elapsed;
                ticker.reset_at(next_frame);
                skipped = 0;
            }
            let next = if timed_work(&c) { c.update(now()) } else { None };
            inner.kcp_parked.store(next.is_none(), Ordering::Relaxed);
            if inner.coalesce_idle && next.is_none() {
                skipped = c.idle_skip_ticks();
                if skipped != 0 {
                    ticker.reset_at(next_frame + inner.frame_interval * skipped);
                }
            }
            inner.writer_parked.store(skipped != 0, Ordering::Relaxed);
"""),
    ("""            _ = ticker.tick() => {
                let stream = Arc::clone(&inner.stream);
                let mut c = inner.core.lock().unwrap_or_else(PoisonError::into_inner);
                c.tick(now(), &mut |s| stream.write_sample(s));
            }
""", """            scheduled = ticker.tick() => {
                let actual = tokio::time::Instant::now();
                next_frame = following_frame(scheduled, actual, inner.frame_interval);
                let stream = Arc::clone(&inner.stream);
                let mut c = inner.core.lock().unwrap_or_else(PoisonError::into_inner);
                if c.is_closed() { return; }
                c.advance_idle_ticks(skipped);
                skipped = 0;
                inner.writer_parked.store(false, Ordering::Relaxed);
                #[cfg(test)]
                inner.frame_ticks.fetch_add(1, Ordering::Relaxed);
                c.tick(now(), &mut |s| stream.write_sample(s));
            }
"""),
    ("fn sleep_until(at: Option<Instant>) -> impl Future<Output = ()> {\n", """// Slots strictly before now; a slot at now remains eligible for active work.
fn elapsed_idle_slots(first: tokio::time::Instant, now: tokio::time::Instant,
    period: Duration, budget: u32) -> u32 {
    let elapsed = now.saturating_duration_since(first).as_nanos();
    if elapsed == 0 { return 0; }
    (((elapsed - 1) / period.as_nanos() + 1).min(u128::from(budget))) as u32
}

// Match Tokio's Skip grid for a late tick (its 5ms missed-tick tolerance).
fn following_frame(scheduled: tokio::time::Instant, actual: tokio::time::Instant,
    period: Duration) -> tokio::time::Instant {
    let late = actual.saturating_duration_since(scheduled);
    if late <= Duration::from_millis(5) {
        scheduled + period
    } else {
        let remainder = (late.as_nanos() % period.as_nanos()) as u64;
        actual + period - Duration::from_nanos(remainder)
    }
}

fn sleep_until(at: Option<Instant>) -> impl Future<Output = ()> {
"""),
    ("    #[tokio::test(start_paused = true)]\n    async fn idle_readers_sleep_and_receive_after_idle() {\n", """    #[derive(Default)]
    struct ClockSink(Mutex<Vec<(tokio::time::Instant, Vec<u8>)>>);
    impl Stream for ClockSink {
        fn write_sample(&self, s: &[u8]) -> bool {
            self.0.lock().unwrap().push((tokio::time::Instant::now(), s.to_vec()));
            true
        }
    }

    async fn clock_case(fps: u32, batch: usize, coalesce: bool) -> (usize, usize, usize) {
        let cfg = Config {
            channel_id: "clock-lab".into(), room_url: "local".into(),
            options: Options::with_defaults(fps, batch), constrained: true,
            carrier: Carrier::Vp9,
        };
        let sink = Arc::new(ClockSink::default());
        let (t, _events, task) = Transport::start_with_idle_mode(
            Channel::with_epoch(&cfg, now(), 7), &cfg, sink.clone(), coalesce);
        t.confirm_peer(&format_peer_id(9)).unwrap();
        tokio::task::yield_now().await;
        for _ in 0..2100 {
            tokio::time::advance(Duration::from_millis(1)).await;
            tokio::task::yield_now().await;
        }
        let (frames, forced) = {
            let s = sink.0.lock().unwrap();
            assert!(s.windows(2).all(|p| p[1].0 - p[0].0 <= Duration::from_millis(110)));
            (s.len(), s.iter().filter(|(_, s)| s.len() >= crate::vp9::KEYFRAME_SPAN).count())
        };
        let ticks = t.inner.frame_ticks.load(Ordering::Relaxed);
        assert!(frames >= 20 && frames <= 24, "carrier cadence changed: {frames}");
        assert_eq!(forced, 1);
        let before = tokio::time::Instant::now();
        let marker = b"clock-lab-datagram-resume";
        t.send_datagram(marker).unwrap();
        for _ in 0..(1000 / fps + 5) {
            tokio::time::advance(Duration::from_millis(1)).await;
            tokio::task::yield_now().await;
        }
        {
            let s = sink.0.lock().unwrap();
            let at = s.iter().find(|(_, s)| s.windows(marker.len()).any(|w| w == marker))
                .expect("datagram did not wake idle writer").0;
            assert!(at - before <= Duration::from_millis(u64::from(1000 / fps + 5)));
        }
        t.request_keyframe();
        for _ in 0..110 {
            tokio::time::advance(Duration::from_millis(1)).await;
            tokio::task::yield_now().await;
        }
        assert!(sink.0.lock().unwrap().iter().filter(|(_, s)| s.len() >= crate::vp9::KEYFRAME_SPAN).count() >= 2);
        t.reset_peer();
        t.close();
        task.await.unwrap();
        (ticks, frames, forced)
    }

    #[tokio::test(start_paused = true)]
    async fn pixel353_idle_clock_preserves_carrier_and_wakes_datagram() {
        for (fps, batch) in [(30, 64), (60, 32)] {
            let a = clock_case(fps, batch, false).await;
            let b = clock_case(fps, batch, true).await;
            println!("IDLE_CLOCK fps={fps} batch={batch} baseline={a:?} coalesced={b:?}");
            assert_eq!(a.1, b.1, "idle sample count changed");
            assert_eq!(a.2, b.2, "forced sample count changed");
            assert!(b.0 * 2 < a.0, "writer tick reduction too small");
        }
    }

    #[tokio::test(start_paused = true)]
    async fn idle_readers_sleep_and_receive_after_idle() {
""")
])
