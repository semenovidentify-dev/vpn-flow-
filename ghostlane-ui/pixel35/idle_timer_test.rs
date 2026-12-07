// The same test runs on Connection with VPNFLOW_V34_BASELINE=1 and on V35.
use olc_vp8channel::{Carrier, Channel, Config, Options, Stream, Transport};
use std::sync::{Arc, atomic::{AtomicUsize, Ordering}};
use std::time::Duration;
use tokio::time::{advance, Instant};

#[derive(Default)]
struct Track(AtomicUsize);
impl Stream for Track {
    fn write_sample(&self, _: &[u8]) -> bool {
        self.0.fetch_add(1, Ordering::Relaxed);
        true
    }
}

#[tokio::test(start_paused = true)]
async fn idle_timers_and_first_send() {
    let cfg = Config {
        channel_id: "timer".into(), room_url: "local".into(),
        options: Options::with_defaults(30, 64), constrained: true, carrier: Carrier::Vp9,
    };
    let track = Arc::new(Track::default());
    let channel = Channel::with_epoch(&cfg, Instant::now().into_std(), 7);
    let (t, _events, driver) = Transport::start_with(channel, &cfg, track.clone());
    let deadlines = || t.with_channel(|c| [
        c.data.rt.as_ref().unwrap().next_update,
        c.control.rt.as_ref().unwrap().next_update,
    ]);
    tokio::task::yield_now().await;
    let mut previous = deadlines();
    let mut moved = [0; 2];
    for _ in 0..1000 {
        advance(Duration::from_millis(1)).await;
        tokio::task::yield_now().await;
        let next = deadlines();
        for i in 0..2 { moved[i] += usize::from(next[i] != previous[i]); }
        previous = next;
    }
    let frames = track.0.load(Ordering::Relaxed);
    println!("idle_ms=1000 KCP_deadline_advances={moved:?} carrier_samples={frames}");
    assert!(frames > 0);
    if std::env::var_os("VPNFLOW_V34_BASELINE").is_some() {
        assert!(moved.iter().all(|n| *n >= 80));
    } else {
        assert_eq!(moved, [0, 0]);
        // After the idle period there is no KCP sleep scheduled. A local
        // send must rearm it before the next 33ms carrier tick.
        advance(Duration::from_millis(2)).await;
        tokio::task::yield_now().await;
        t.send(b"resume").await.unwrap();
        tokio::task::yield_now().await;
        assert!(deadlines()[0] > Instant::now().into_std());
        let next = deadlines();
        advance(Duration::from_millis(12)).await;
        tokio::task::yield_now().await;
        assert!(deadlines()[0] > next[0], "unacknowledged send lost its retransmit timer");
    }
    t.close();
    driver.await.unwrap();
}
