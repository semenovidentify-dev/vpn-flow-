
    // A real loopback request must be pending. Merely cancelling an unpolled
    // future doesn't exercise the ownership transition on either provider.
    async fn stalled_join_stop(provider: &str, signaling: bool) {
        use tokio::io::AsyncReadExt;
        use tokio::time::{timeout, Instant};
        use tokio_util::sync::CancellationToken;

        let listener = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
        let addr = listener.local_addr().unwrap();
        let base = if signaling {
            talk_stub().await.0
        } else {
            format!("http://{addr}")
        };
        let (room, transport) = match provider {
            "mtslink" => ("https://my.mts-link.ru/j/100200300/20300400500", "vp8channel"),
            "ktalk" => (TALK_LINK, "datachannel"),
            _ => unreachable!(),
        };
        let mut data = serde_json::json!({
            "url": room, "key": "11".repeat(32), "provider":provider,
            "device_id":"test", "ice_local_ip":"127.0.0.1",
            "socks":"127.0.0.1:0", "provider_base":base, "transport":transport
        });
        if signaling {
            data["engine_extra"] = serde_json::json!({"ws_url":format!("ws://{addr}/jitsi/xmpp-websocket")});
        }
        let cfg = Config::from_json(data.to_string().as_bytes()).unwrap();
        let stop = CancellationToken::new();
        let mut task = tokio::spawn(crate::Client::run(cfg, stop.clone(), |_| panic!("unexpected ready")));
        let mut stream = tokio::select! {
            result = &mut task => panic!("client returned before the fixture: {result:?}"),
            conn = timeout(Duration::from_secs(8), listener.accept()) => conn.unwrap().unwrap().0,
        };
        let mut buf = [0; 4096];
        let n = timeout(Duration::from_secs(3), stream.read(&mut buf)).await.unwrap().unwrap();
        assert!(n > 0);
        let start = Instant::now();
        stop.cancel();
        let baseline = std::env::var_os("OBHODUS_BASELINE_367").is_some();
        let budget = Duration::from_millis(if baseline { 5250 } else { 1000 });
        let result = timeout(budget, &mut task).await;
        let elapsed = start.elapsed().as_micros();
        if baseline {
            println!("BASELINE_STOP provider={provider} signaling={signaling} wait_us={elapsed} still_running={}",result.is_err());
            if result.is_err() {
                task.abort();
                let _ = task.await;
            }
            return;
        }
        result.expect("stop deadline exceeded").unwrap().unwrap();
        let mut tail = Vec::new();
        timeout(Duration::from_secs(1), stream.read_to_end(&mut tail))
            .await.expect("abandoned provider socket").unwrap();
        assert!(timeout(Duration::from_millis(40), listener.accept()).await.is_err());
        println!("CANCELLED_CLOSED provider={provider} signaling={signaling} wait_us={elapsed}");
    }

    #[tokio::test]
    async fn obhodus_stop_mts_auth() { stalled_join_stop("mtslink", false).await; }
    #[tokio::test]
    async fn obhodus_stop_talk_auth() { stalled_join_stop("ktalk", false).await; }
    #[tokio::test]
    async fn obhodus_stop_talk_signaling() { stalled_join_stop("ktalk", true).await; }
