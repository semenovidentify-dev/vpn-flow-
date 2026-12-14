
// Appended only to the disposable host copy after checking the 331 manifest.
#[cfg(test)]
mod dwell_probe {
    use super::*;
    use crate::channel::{Carrier, Options};
    use crate::segment::{tests::seg, CMD_ACK, CMD_PUSH};
    use crate::wire::{epoch_header, format_peer_id};

    static LINES: Mutex<Vec<String>> = Mutex::new(Vec::new());
    struct Sink;
    impl Stream for Sink {
        fn write_sample(&self, _: &[u8]) -> bool { true }
    }

    fn number(s: &str, name: &str) -> u64 {
        s.split_whitespace().filter_map(|x| x.split_once('='))
            .find(|kv| kv.0 == name).unwrap().1.parse().unwrap()
    }

    async fn case(kind: &str, period: u64) -> (u64, u64, u64) {
        let cfg = Config {
            channel_id: "fixture".into(), room_url: "local".into(),
            options: Options::with_defaults(60, 64), constrained: true, carrier: Carrier::Vp9,
        };
        let ch = Channel::with_epoch(&cfg, now(), 7);
        let token = ch.token();
        let (t, _events, task) = Transport::start_with(ch, &cfg, Arc::new(Sink));
        LINES.lock().unwrap().clear();
        t.set_carrier_meter(|line| LINES.lock().unwrap().push(line.to_owned()));
        t.set_idle_lab_enabled(true);
        t.confirm_peer(&format_peer_id(9)).unwrap();
        let peer = epoch_header(token, 9, 7);
        let mut extra = match kind {
            "foreign" => epoch_header(token ^ 1, 13, 11),
            "dst" => epoch_header(token, 13, 11),
            "epoch" => epoch_header(token, 13, 0),
            _ => peer,
        }.to_vec();
        if kind == "ack" || kind == "repeat" {
            let mut segment = if kind == "ack" { seg(CMD_ACK, 0, 0) } else { seg(CMD_PUSH, 0, 1) };
            segment[6..8].copy_from_slice(&512u16.to_le_bytes());
            // SN immediately behind the initial receive window. No new stream bytes.
            segment[12..16].copy_from_slice(&u32::MAX.to_le_bytes());
            olc_kcp::link::wrap_into(&mut extra, &[], &segment);
        }
        // Identical 10 Hz valid peer keepalives. No app traffic or real sockets.
        for ms in 0..61_000u64 {
            if ms % 100 == 0 { t.handle_incoming_frame(&peer); }
            if ms > 0 && period > 0 && ms % period == 0 { t.handle_incoming_frame(&extra); }
            tokio::time::advance(Duration::from_millis(1)).await;
            tokio::task::yield_now().await;
        }
        t.close();
        task.await.unwrap();
        let lines = LINES.lock().unwrap();
        assert_eq!(lines.len(), 2);
        let carrier = &lines[0];
        let idle = &lines[1];
        for field in ["interval_ms", "ticks", "other", "relaxed"] {
            assert_eq!(number(carrier, field), number(idle, field));
        }
        println!("DWELL kind={kind} period={period} {carrier}");
        println!("DWELL kind={kind} period={period} {idle}");
        let result = (number(idle, "ticks"), number(idle, "relaxed"), number(carrier, "tx"));
        if matches!(kind, "foreign" | "dst" | "epoch") {
            assert_eq!(number(idle, "other"), number(idle, kind));
            assert!(number(idle, "other") >= 1199);
        }
        if kind == "ack" || kind == "repeat" {
            let k = if kind == "ack" { "ack" } else { "rep" };
            assert!(number(idle, k) >= 6);
            assert_eq!(number(idle, k), number(idle, "rdata"));
            assert_eq!(result.1 == 0, period < 5000);
        }
        result
    }

    #[tokio::test(start_paused = true)]
    async fn compare_causes() {
        let reference = case("quiet", 0).await;
        assert!(reference.1 > 0);
        for kind in ["foreign", "dst", "epoch"] {
            assert_eq!(reference, case(kind, 50).await);
        }
        for kind in ["ack", "repeat"] {
            let frequent = case(kind, 3000).await;
            let sparse = case(kind, 8000).await;
            assert!(frequent.2 > sparse.2 && sparse.2 > reference.2);
        }
    }
}
