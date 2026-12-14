
#[cfg(test)]
mod pixel3630 {
    use super::*;
    use crate::channel::{Carrier, Options};
    use crate::wire::{epoch_header, format_peer_id, EPOCH_HDR_LEN};
    use crate::vp9;

    #[derive(Default)]
    struct Capture(Mutex<Vec<Vec<u8>>>);
    impl Stream for Capture {
        fn write_sample(&self, sample: &[u8]) -> bool {
            self.0.lock().unwrap().push(sample.to_vec());
            true
        }
    }

    // Two real channel/KCP implementations on a paused Tokio clock. No SFU,
    // radio or wall time. The remote uses a 60 Hz writer and addresses control
    // replies as a server would. Service messages are synthetic, not a codec.
    async fn case(loss: bool, phase: Option<u64>) -> (usize, usize, usize, usize) {
        let cfg = Config {
            channel_id: "local".into(), room_url: "local".into(),
            options: Options::with_defaults(60, 64), constrained: true, carrier: Carrier::Vp9,
        };
        let capture = Arc::new(Capture::default());
        let (t, _events, task) = Transport::start_with(
            Channel::with_epoch(&cfg, now(), 7), &cfg, capture.clone());
        t.set_idle_lab_enabled(true);
        t.confirm_peer(&format_peer_id(9)).unwrap();
        let mut r = Channel::with_epoch(&cfg, now(), 9);
        r.connect(now());
        r.confirm_peer(&format_peer_id(7), now()).unwrap();
        r.control.set_header(epoch_header(r.token(), r.control_epoch(), 7 | 0x80000000));
        // A second client substitutes for the server and expects addressed control.
        t.with_channel(|c| c.control.set_header(epoch_header(c.token(), c.control_epoch(), r.control_epoch())));
        let mut ticks = 0;
        let (mut frames, mut bytes, mut keys, mut delivered) = (0, 0, 0, 0);
        let mut resumed = None;
        t.send(b"open").await.unwrap();
        // Cut the uplink for just over the real 3 s blackout threshold.
        // Then warm up to 12 s and measure 30 s at identical offered load.
        for ms in 0..42_080u64 {
            if ms == 12_000 {
                ticks = t.inner.frame_ticks.load(Ordering::Relaxed);
                assert_eq!(delivered, 1, "the initial message must recover");
                assert_eq!(t.with_channel(|c| c.pixel3630_limit() > 0), loss);
            }
            if (12_000..42_000).contains(&ms) {
                if let Some(offset) = phase {
                    if (ms - 12_000) % 10_000 == 0 { t.send(b"nop").await.unwrap(); }
                    if (ms - 12_000) % 10_000 == offset { t.control_send(b"ping").await.unwrap(); }
                }
            }
            if ms == 42_000 {
                ticks = t.inner.frame_ticks.load(Ordering::Relaxed) - ticks;
                assert_eq!(t.with_channel(|c| c.pixel3630_limit() > 0), loss);
                t.send(b"resume").await.unwrap();
                t.send_datagram(b"udp-resume").unwrap();
            }
            tokio::time::advance(Duration::from_millis(1)).await;
            tokio::task::yield_now().await;
            for f in capture.0.lock().unwrap().drain(..) {
                let plain = vp9::undress(&f).unwrap();
                if (12_000..42_000).contains(&ms) {
                    frames += 1;
                    bytes += f.len();
                    keys += usize::from(f.len() == vp9::KEYFRAME_SPAN && plain.len() == EPOCH_HDR_LEN);
                }
                if loss && ms < 3200 { continue; }
                if plain.ends_with(b"udp-resume") { resumed = Some(ms - 42_000); }
                r.handle_incoming_frame(plain, now());
                while let Some(msg) = r.read_data() {
                    if delivered == 0 { assert_eq!(msg, b"open"); }
                    else if ms >= 42_000 { assert_eq!(msg, b"resume"); assert!(ms <= 42_020); }
                    else { assert_eq!(msg, b"nop"); }
                    delivered += 1;
                }
                if let Some(msg) = r.read_control() {
                    assert_eq!(msg, b"ping");
                    r.control_send(b"pong", now()).unwrap();
                }
            }
            if ms * 60 / 1000 != (ms + 1) * 60 / 1000 {
                r.update(now());
                r.tick(now(), &mut |f| {
                    t.handle_incoming_frame(vp9::undress(f).unwrap());
                    true
                });
            }
        }
        assert!(resumed.unwrap() <= 20);
        assert_eq!(delivered, if phase.is_some() { 5 } else { 2 });
        if phase.is_some() {
            for _ in 0..3 {
                assert_eq!(t.with_channel(|c| c.read_control()).unwrap(), b"pong");
            }
        }
        assert_eq!(keys, 15);
        println!("OBHODUS_IDLE loss={loss} phase={phase:?} ticks={ticks} samples={frames} bytes={bytes} forced={keys} udp_resume_ms={}", resumed.unwrap());
        t.close();
        task.await.unwrap();
        (ticks, frames, bytes, keys)
    }

    #[tokio::test(start_paused = true)]
    async fn recovered_cap_matches_clean_idle_and_wakes_on_data() {
        let clean = case(false, None).await;
        let recovered = case(true, None).await;
        assert_eq!(clean, recovered);
        assert!(clean.0 < 160 && clean.1 < 150);
    }

    #[tokio::test(start_paused = true)]
    async fn control_phase_and_recovery_preserve_delivery() {
        for phase in [Some(0), Some(5000)] {
            let clean = case(false, phase).await;
            let recovered = case(true, phase).await;
            assert_eq!(clean, recovered);
        }
    }

    #[tokio::test(start_paused = true)]
    #[ignore = "also runs on the unmodified delivery to establish baseline"]
    async fn carrier_comparison() {
        for phase in [None, Some(0), Some(5000)] {
            case(false, phase).await;
            case(true, phase).await;
        }
    }
}
