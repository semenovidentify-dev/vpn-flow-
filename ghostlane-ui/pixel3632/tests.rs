
#[cfg(test)]
mod pixel3632 {
    use super::*;
    use crate::segment::{tests::seg, CMD_ACK, CMD_PUSH, CMD_WASK};
    use crate::wire::{append_batch_packet, KCP_BATCH_MAGIC};

    fn packet(cmd: u8, sn: u32, length: u32, window: u16) -> Vec<u8> {
        let mut segment = seg(cmd, 0, length);
        segment[6..8].copy_from_slice(&window.to_le_bytes());
        segment[12..16].copy_from_slice(&sn.to_le_bytes());
        let mut result = Vec::new();
        olc_kcp::link::wrap_into(&mut result, &[], &segment);
        result
    }

    fn envelope(c: &Channel, data: &[u8]) -> Vec<u8> {
        let mut frame = epoch_header(c.token(), 9, 7).to_vec();
        frame.extend_from_slice(data);
        frame
    }

    fn batch(data: &[u8]) -> Vec<u8> {
        let mut v = KCP_BATCH_MAGIC.to_vec();
        append_batch_packet(&mut v, data);
        v
    }

    fn quiet(now: Instant, lab: bool) -> Channel {
        let cfg = Config {
            channel_id: "local".into(), room_url: "local".into(),
            options: Options::with_defaults(60, 64), constrained: true, carrier: Carrier::Vp9,
        };
        let start = now - Duration::from_secs(8);
        let mut c = Channel::with_epoch(&cfg, start, 7);
        c.connect(start);
        c.set_idle_lab_enabled(lab);
        c.confirm_peer(&format_peer_id(9), start).unwrap();
        let initial = envelope(&c, &packet(CMD_ACK, u32::MAX, 0, 512));
        c.handle_incoming_frame(&initial, start);
        for i in 0..=480 {
            let at = start + Duration::from_micros(i * 1_000_000 / 60);
            if i % 60 == 0 { c.handle_incoming_frame(&envelope(&c, &[]), at); }
            c.tick(at, &mut |_| true);
        }
        assert_eq!(c.refresh_idle_lab(now), lab);
        c
    }

    #[test]
    fn old_ack_keeps_dwell_only_with_unchanged_open_window() {
        let now = Instant::now();
        for metered in [true, false] {
            for wrapped in [true, false] {
                let mut c = quiet(now, true);
                if metered { c.meter = Some(|_| {}); }
                let since = c.idle_quiet_since;
                let mut data = packet(CMD_ACK, u32::MAX, 0, 512);
                if wrapped { data = batch(&data); }
                assert_eq!(c.handle_incoming_frame(&envelope(&c, &data), now), Inbound::Data);
                assert_eq!(c.idle_quiet_since, since);
                assert!(c.refresh_idle_lab(now));
                assert_eq!(c.data.rt.as_ref().unwrap().sess.kcp().counters().in_ack_segs, 2);
                for window in [500, 0] {
                    let change = envelope(&c, &packet(CMD_ACK, u32::MAX, 0, window));
                    c.handle_incoming_frame(&change, now);
                    assert!(c.idle_quiet_since.is_none());
                    assert!(c.after_duplicate.is_none());
                    assert_eq!(c.data.rt.as_ref().unwrap().sess.kcp().rmt_wnd(), u32::from(window));
                    c.tick(now, &mut |_| true);
                }
            }
        }
    }

    #[test]
    fn duplicate_ack_uses_original_slot_and_bytes_before_resume() {
        let now = Instant::now();
        let mut a = quiet(now, true);
        let mut b = quiet(now, false);
        let original = a.idle_quiet_since;
        let duplicate = batch(&packet(CMD_PUSH, u32::MAX, 4, 512));
        let mut sent = vec![];
        for c in [&mut a, &mut b] {
            c.handle_incoming_frame(&envelope(c, &duplicate), now);
            assert_eq!(c.idle_reservation(), (0, false));
            assert_eq!(c.data.acks.as_ref().unwrap().len(), 1);
            let mut out = vec![];
            c.tick(now + Duration::from_millis(16), &mut |b| { out.push(b.to_vec()); true });
            assert_eq!(out.len(), 1);
            sent.push(out);
            assert!(c.after_duplicate.is_none());
        }
        assert_eq!(sent[0], sent[1]);
        assert_eq!(a.idle_quiet_since, original);
        assert!(a.refresh_idle_lab(now + Duration::from_millis(17)));
        assert!(b.idle_quiet_since.is_none());
    }

    #[test]
    fn refusal_work_loss_and_epoch_cancel_resume() {
        for event in 0..10 {
            let now = Instant::now();
            let mut c = quiet(now, true);
            let duplicate = envelope(&c, &packet(CMD_PUSH, u32::MAX, 5, 512));
            c.handle_incoming_frame(&duplicate, now);
            assert!(c.after_duplicate.is_some());
            let mut at = now;
            match event {
                0 => {},
                1 => c.request_keyframe(),
                2 => c.notify_link_health(true),
                3 => c.send_datagram(b"queued").unwrap(),
                4 => c.restart_planes(now),
                5 => c.control_send(b"control", now).unwrap(),
                6 => { c.handle_incoming_frame(&duplicate, now); },
                7 => c.send(b"send", now).unwrap(),
                8 => c.note_idle_lab_activity(),
                _ => {
                    at += Duration::from_secs(4);
                    c.handle_incoming_frame(&envelope(&c, &[]), at);
                }
            }
            let mut rejected = vec![];
            c.tick(at, &mut |s| { rejected.push(s.to_vec()); event != 0 });
            assert!(c.after_duplicate.is_none());
            assert!(!c.refresh_idle_lab(at), "event={event}");
            if event == 0 {
                let mut retry = vec![];
                assert_eq!(c.idle_reservation(), (0, false));
                c.tick(at + Duration::from_millis(17), &mut |s| { retry.push(s.to_vec()); true });
                assert_eq!(retry, rejected);
                assert_eq!(retry.len(), 1);
            }
        }
    }

    #[test]
    fn actual_data_malformed_mixed_or_new_delivery_evidence_restart_wait() {
        let now = Instant::now();
        let a = packet(CMD_ACK, u32::MAX, 0, 512);
        let mut corrupt = a.clone();
        *corrupt.last_mut().unwrap() ^= 1;
        let mut newer = seg(CMD_ACK, 2000, 0);
        newer[6..8].copy_from_slice(&512u16.to_le_bytes());
        let mut fresh = vec![];
        olc_kcp::link::wrap_into(&mut fresh, &[], &newer);
        let mut mixed = batch(&a);
        append_batch_packet(&mut mixed, &packet(CMD_PUSH, u32::MAX, 2, 512));
        for body in [
            corrupt, fresh, mixed, [batch(&a), vec![0]].concat(), packet(CMD_WASK, 0, 0, 512),
            packet(CMD_PUSH, 0, 1, 512), packet(CMD_PUSH, 2, 1, 512),
            packet(CMD_PUSH, 9999, 1, 512), packet(CMD_PUSH, u32::MAX, 0, 512),
        ] {
            let mut c = quiet(now, true);
            c.handle_incoming_frame(&envelope(&c, &body), now);
            assert!(c.idle_quiet_since.is_none());
            assert!(c.after_duplicate.is_none());
        }
    }
}
