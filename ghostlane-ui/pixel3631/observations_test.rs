
#[cfg(test)]
mod pixel3631 {
    use super::*;
    use crate::segment::{tests::seg, CMD_ACK, CMD_PUSH};

    fn channel(t: Instant, metered: bool) -> Channel {
        let cfg = Config {
            channel_id: "fixture".into(), room_url: "local".into(),
            options: Options::with_defaults(60, 64), constrained: true, carrier: Carrier::Vp9,
        };
        let mut c = Channel::with_epoch(&cfg, t, 7);
        c.connect(t);
        if metered { c.meter = Some(|_| {}); }
        c.set_idle_lab_enabled(true);
        c.confirm_peer(&format_peer_id(9), t).unwrap();
        receive(&mut c, t, &[]);
        c
    }

    fn receive(c: &mut Channel, now: Instant, body: &[u8]) {
        let mut frame = epoch_header(c.token(), 9, 7).to_vec();
        if !body.is_empty() { olc_kcp::link::wrap_into(&mut frame, &[], body); }
        let v = c.handle_incoming_frame(&frame, now);
        c.observe_rx(v);
    }

    #[test]
    fn exact_partition_and_unchanged_output_with_or_without_meter() {
        let t = Instant::now();
        // The generic seg() fixture advertises a zero remote window, which
        // independently holds the KCP probe timer open. Isolate an ACK here.
        let mut open_ack = seg(CMD_ACK, 0, 0);
        open_ack[6..8].copy_from_slice(&512u16.to_le_bytes());
        let run = |metered| {
            let mut c = channel(t, metered);
            let mut samples = Vec::new();
            for i in 0..=660 {
                let now = t + Duration::from_micros(i * 1_000_000 / 60);
                if i % 30 == 0 { receive(&mut c, now, &[]); }
                if i == 350 { receive(&mut c, now, &open_ack); }
                if i == 400 { c.request_keyframe(); }
                c.tick(now, &mut |s| { samples.push((i, s.len())); true });
            }
            let m = &c.counts;
            assert_eq!(m.ticks, if metered { 661 } else { 0 });
            assert_eq!(m.ticks, m.relaxed + m.idle.gates.iter().sum::<u64>());
            assert_eq!(m.idle.ack, u64::from(metered));
            if metered {
                assert!(m.relaxed > 0 && m.idle.gates[Gate::Wait as usize] > 0);
                assert_eq!(m.idle.resets[Reset::Key as usize], 1);
            }
            samples
        };
        assert_eq!(run(true), run(false));
    }

    #[test]
    fn one_interruption_per_dwell_even_with_multiple_packets() {
        let t = Instant::now();
        let mut c = channel(t, true);
        let push = seg(CMD_PUSH, 0, 1);
        let ack = seg(CMD_ACK, 0, 0);
        receive(&mut c, t, &push);
        c.idle_quiet_since = Some(t);
        receive(&mut c, t, &push);
        receive(&mut c, t, &ack);
        assert!(c.idle_quiet_since.is_none());
        c.idle_quiet_since = Some(t);
        let mut both = ack.clone();
        both.extend(&push);
        receive(&mut c, t, &both);
        c.idle_quiet_since = Some(t);
        receive(&mut c, t, &[1, 2]);
        c.idle_quiet_since = Some(t);
        receive(&mut c, t, &[ack.as_slice(), ack.as_slice()].concat());
        let d = &c.counts.idle;
        assert_eq!(d.resets[Reset::RxData as usize], 4);
        assert_eq!((d.ack, d.repeat, d.mixed), (1, 1, 1));
    }

    #[test]
    fn other_partition_and_session_reset() {
        let t = Instant::now();
        let mut c = channel(t, true);
        for v in [Inbound::ForeignToken, Inbound::Loopback, Inbound::NotForUs,
            Inbound::ControlNotOurs, Inbound::BadHeader, Inbound::Datagram(false),
            Inbound::DataOtherEpoch, Inbound::DataUnconfirmed, Inbound::DatagramBatch(0),
            Inbound::Data, Inbound::Control, Inbound::Datagram(true)] {
            c.observe_rx(v);
        }
        assert_eq!(c.counts.idle.other, [1; 8]);
        assert_eq!(c.counts.other, 8);
        c.restart_planes(t);
        assert_eq!(c.counts.idle.other, [0; 8]);
    }

    #[test]
    fn stale_gap_health_deadline_and_separate_window_reset() {
        let t = Instant::now();
        let mut c = channel(t, true);
        c.tick(t, &mut |_| true);
        c.tick(t, &mut |_| true);
        assert!(c.idle_quiet_since.is_some());
        let later = t + Duration::from_secs(4);
        receive(&mut c, later, &[]);
        c.tick(later, &mut |_| true);
        c.note_idle_lab_activity();
        c.tick(later, &mut |_| true);
        c.notify_link_health(true);
        c.tick(t + Duration::from_secs(60), &mut |_| true);
        let (_, totals, _) = c.take_power().unwrap();
        for r in [Reset::Stale, Reset::Timer, Reset::Link] {
            assert_eq!(totals.idle.resets[r as usize], 1);
        }
        assert_eq!(totals.idle.gates[Gate::Health as usize], 1);
        assert_eq!(c.counts.idle.resets, [0; 12]);
        assert_eq!(c.counts.idle.gates, [0; 8]);
        println!("idle331 interval_ms=60000 ticks={} relaxed={} other={} {}",
            totals.ticks, totals.relaxed, totals.other, totals.idle);
    }

    #[test]
    fn quiet_criteria_match_delivery_across_data_and_control_work() {
        let t = Instant::now();
        let mut c = channel(t, true);
        for i in 0..850 {
            let now = t + Duration::from_millis(i * 17);
            if i == 5 { c.set_idle_lab_enabled(false); }
            if i == 8 { c.set_idle_lab_enabled(true); }
            if i == 250 { c.notify_link_health(true); }
            if i == 260 { c.notify_link_health(false); }
            if i == 280 { receive(&mut c, now, &[]); }
            if i == 290 { c.send_datagram(&[4]).unwrap(); }
            if i == 310 { c.control_send(&[1, 2, 3], now).unwrap(); }
            if i == 340 { c.send(&[4, 5, 6], now).unwrap(); }
            if i % 60 == 0 && i > 300 { receive(&mut c, now, &[]); }
            c.update(now);
            assert_eq!(c.idle_lab_quiet(now), c.stock_quiet(now));
            assert_eq!(c.idle_lab_quiet_after_writer(now), c.stock_after(now));
            c.tick(now, &mut |_| true);
        }
        for g in [Gate::Off, Gate::Health, Gate::Stale, Gate::Data, Gate::Control, Gate::Writer] {
            assert!(c.counts.idle.gates[g as usize] > 0);
        }
    }
}
