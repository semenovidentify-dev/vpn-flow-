// Included ONLY inside the upstream vp8link test module in a disposable copy.
struct Replay {
    seq: u16,
    payload: vp9::Payloader,
    reader: olc_vp8channel::rtp_reader::TrackReader,
    samples: u64,
    bytes: u64,
    packets: u64,
}

impl Replay {
    fn new() -> Self {
        Self {
            seq: 65500,
            payload: vp9::Payloader::with_picture_id(0),
            reader: olc_vp8channel::rtp_reader::TrackReader::new(Carrier::Vp9, "video/VP9").unwrap(),
            samples: 0, bytes: 0, packets: 0,
        }
    }

    fn forward(&mut self, data: &[u8], handler: &FrameHandler) {
        let chunks = self.payload.payload(olc_vp8channel::rtp::PAYLOAD_MTU, data);
        self.samples += 1;
        self.bytes += data.len() as u64;
        self.packets += chunks.len() as u64;
        for (i, p) in chunks.iter().enumerate() {
            self.reader.push(self.seq, i + 1 == chunks.len(), 98, p,
                tokio::time::Instant::now().into_std(), &mut |f| handler(f));
            self.seq = self.seq.wrapping_add(1);
        }
    }
}

#[tokio::test(start_paused = true)]
async fn energy_path_replay() {
    use olc_wire::record::{KeySet, Lane as RecordLane, Role};
    use tokio::io::{AsyncReadExt, AsyncWriteExt};
    use tokio::time::Instant;
    let mode = std::env::var("OBHODUS_WORKLOAD").unwrap();
    let (a, b) = pair(Carrier::Vp9, false);
    *locked(&a.engine.replay) = Some(Replay::new());
    *locked(&b.engine.replay) = Some(Replay::new());
    // ANDROID_TEST_OPTIONS
    a.link.confirm_peer(&b.link.transport.local_peer_id()).unwrap();
    b.link.confirm_peer(&a.link.transport.local_peer_id()).unwrap();
    let features = olc_muxconn::Features {
        max_payload_size: MAX_PAYLOAD_SIZE,
        write_interval: Duration::ZERO,
    };
    let make = |r: &Run, role| {
        let (lane, io) = crate::plane::PlaneLane::new(
            r.link.clone(), Arc::new(KeySet::new(&[77; 32], role).unwrap()),
            &features, RecordLane::Data,
        );
        r.link.set_data(Some(lane.clone()));
        let config = olc_smux::Config::client_data(MAX_PAYLOAD_SIZE, true);
        let (session, driver) = match role {
            Role::Client => olc_smux::Session::client(io, config),
            Role::Server => olc_smux::Session::server(io, config),
        }.unwrap();
        tokio::spawn(driver);
        (lane, session)
    };
    let (_al, client) = make(&a, Role::Client);
    let (_bl, server) = make(&b, Role::Server);
    let (up, down) = tokio::join!(client.open_stream(), server.accept_stream());
    let (mut client_stream, mut server_stream) = (up.unwrap(), down.unwrap());
    let mut total = 0usize;
    let payload: Vec<u8> = (0..262_144u32).map(|i| (i.wrapping_mul(2654435761) >> 17) as u8).collect();
    let mut output = vec![0u8; payload.len()];
    let mut latency = vec![];
    let start = Instant::now();
    if mode == "bulk" {
        let tx = async {
            for _ in 0..96 { server_stream.write_all(&payload).await.unwrap(); }
        };
        let rx = async {
            for _ in 0..96 {
                client_stream.read_exact(&mut output).await.unwrap();
                assert_eq!(output, payload);
                total += output.len();
            }
        };
        tokio::join!(rx, tx);
    } else {
        let media = mode == "bursts";
        assert!(media || mode == "requests");
        for i in 0..if media { 32 } else { 128 } {
            if media { tokio::time::sleep_until(start + Duration::from_millis(i as u64 * 250)).await; }
            let at = Instant::now();
            let n = if media { payload.len() } else { [512,4096,32768,65536][i % 4] };
            let mut query = [0u8; 256];
            let tx = async {
                server_stream.read_exact(&mut query).await.unwrap();
                assert_eq!(query[..], payload[..256]);
                server_stream.write_all(&payload[..n]).await.unwrap();
            };
            let rx = async {
                client_stream.write_all(&payload[..256]).await.unwrap();
                client_stream.read_exact(&mut output[..n]).await.unwrap();
                assert_eq!(output[..n], payload[..n]);
            };
            tokio::join!(rx, tx);
            latency.push(at.elapsed().as_micros());
            total += n;
        }
    }
    let elapsed = start.elapsed().as_micros();
    latency.sort_unstable();
    let p95 = latency.get((latency.len() * 95).div_ceil(100).saturating_sub(1)).copied().unwrap_or(0);
    let mut samples = 0;
    let mut bytes = 0;
    let mut packets = 0;
    let mut retrans = 0;
    for r in [&a, &b] {
        let engine = locked(&r.engine.replay);
        let meter = engine.as_ref().unwrap();
        samples += meter.samples;
        bytes += meter.bytes;
        packets += meter.packets;
        retrans += r.link.transport.with_channel(|c|
            c.data.rt.as_ref().unwrap().sess.kcp().counters().retrans_segs);
    }
    println!("ENERGY_REPLAY mode={mode} useful={total} virtual_us={elapsed} p95_virtual_us={p95} samples={samples} carrier_bytes={bytes} rtp_packets={packets} retrans={retrans} smux_peak={}",client.stats().peak_rx_buffered);
    let _ = client.close();
    let _ = server.close();
    a.link.close().await;
    b.link.close().await;
}
