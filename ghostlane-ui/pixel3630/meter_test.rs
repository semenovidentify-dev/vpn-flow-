
#[cfg(test)]
mod pixel3630_meter {
    use super::*;
    use std::time::Duration;

    #[test]
    fn counts_real_admissions_refusals_peer_activity_and_session_reset() {
        let start = Instant::now();
        let cfg = Config {
            channel_id: "synthetic".into(), room_url: "local".into(),
            options: Options::with_defaults(60, 64), constrained: true, carrier: Carrier::Vp9,
        };
        let mut c = Channel::with_epoch(&cfg, start, 7);
        c.connect(start);
        c.meter = Some(|_| {});
        c.confirm_peer(&format_peer_id(9), start).unwrap();
        let mut actual = Vec::new();
        for i in 0..=3600 {
            let at = start + Duration::from_micros(i * 1_000_000 / 60);
            if i % 6 == 0 {
                let v = c.handle_incoming_frame(&epoch_header(c.token(), 9, 7), at);
                c.observe_rx(v);
            }
            c.tick(at, &mut |s| {
                if i < 10 { return false; }
                actual.push(s.len() as u64);
                true
            });
            if i < 3600 { assert!(c.take_power().is_none()); }
        }
        let (ms, totals, kcp) = c.take_power().unwrap();
        assert_eq!(ms, 60_000);
        assert!(c.take_power().is_none());
        assert_eq!(totals.tx, actual.len() as u64);
        assert_eq!(totals.tx_bytes, actual.iter().sum::<u64>());
        assert_eq!(totals.refused, 1);
        assert_eq!(totals.forced, 30);
        assert_eq!(totals.empty + totals.forced, totals.tx);
        assert_eq!((totals.rx, totals.peer_idle, totals.other), (601, 601, 0));
        assert_eq!(kcp.to_string(), "kout=0 kin=0 retrans=0 repeat=0 drop=0");
        assert!(totals.to_string().split_whitespace().all(|word|
            word.split_once('=').unwrap().1.parse::<u64>().is_ok()));
        c.observe_rx(Inbound::ForeignToken);
        c.restart_planes(start + Duration::from_secs(61));
        assert_eq!(c.counts.rx, 0);
        assert!(c.take_power().is_none());
    }

    #[tokio::test(start_paused = true)]
    async fn capped_idle_requires_fresh_peer_and_no_pending_verdict_or_pacing() {
        let at = tokio::time::Instant::now().into_std();
        let cfg = Config {
            channel_id: "synthetic".into(), room_url: "local".into(),
            options: Options::with_defaults(60, 64), constrained: true, carrier: Carrier::Vp9,
        };
        let mut c = Channel::with_epoch(&cfg, at, 7);
        c.connect(at);
        c.confirm_peer(&format_peer_id(9), at).unwrap();
        c.handle_incoming_frame(&epoch_header(c.token(), 9, 7), at);
        c.tick(at, &mut |_| true);
        assert!(c.writer.data.frames.halve(c.params.full_packets()));
        assert_eq!(c.idle_reservation(), (0, false));
        c.set_idle_lab_enabled(true);
        assert!(c.idle_reservation().0 > 0);
        c.data.rt.as_mut().unwrap().delivery.count(5000, 0, 1, 0);
        assert_eq!(c.idle_reservation(), (0, false));
        c.tick(at, &mut |_| true);
        assert!(c.idle_reservation().0 > 0);
        c.writer.data.pace.rate = 1.0;
        assert_eq!(c.idle_reservation(), (0, false));
        c.writer.data.pace.rate = 0.0;
        c.notify_link_health(true);
        assert_eq!(c.idle_reservation(), (0, false));
        c.notify_link_health(false);
        tokio::time::advance(Duration::from_secs(4)).await;
        assert_eq!(c.idle_reservation(), (0, false));
    }
}
