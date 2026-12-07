// Host regressions at the boundary between the VP8 channel and its carrier.
use olc_vp8channel::wire::{
    parse_epoch_header, split_datagram_batch_payload, split_datagram_payload, DATAGRAM_MAGIC,
    EPOCH_HDR_LEN, MAX_PAYLOAD_SIZE,
};
use olc_vp8channel::{Carrier, Channel, Config, Options};
use std::time::Instant;

fn channel(now: Instant) -> Channel {
    let cfg = Config {
        channel_id: "audit".into(),
        room_url: "https://example.invalid/audit".into(),
        options: Options::with_defaults(30, 64),
        constrained: true,
        carrier: Carrier::Vp8,
    };
    let mut ch = Channel::with_epoch(&cfg, now, 7);
    ch.connect(now);
    ch
}

#[test]
fn reset_discards_old_epoch_work_and_delivers_new_datagram() {
    let now = Instant::now();
    for refuse_first in [false, true] {
        let mut ch = channel(now);
        ch.send_datagram(b"old pending").unwrap();
        if refuse_first {
            ch.tick(now, &mut |_| false);
        }
        ch.send_datagram(b"old queued").unwrap();
        ch.restart_planes(now);
        let fresh = ch.local_epoch();
        ch.send_datagram(b"fresh").unwrap();
        let mut delivered = Vec::new();
        for _ in 0..3 {
            ch.tick(now, &mut |sample| {
                let header = parse_epoch_header(sample).unwrap();
                assert_eq!(header.src, fresh, "stale epoch reached the carrier");
                if let Some(data) = split_datagram_payload(&sample[EPOCH_HDR_LEN..]) {
                    delivered.push(data.to_vec());
                }
                true
            });
        }
        assert_eq!(delivered, [b"fresh".to_vec()]);
    }
}

#[test]
fn maximal_datagram_with_a_successor_obeys_sample_limit_and_fifo() {
    let now = Instant::now();
    for spare in 0..=7 {
        let mut ch = channel(now);
        let big = vec![1; MAX_PAYLOAD_SIZE - EPOCH_HDR_LEN - DATAGRAM_MAGIC.len() - spare];
        ch.send_datagram(&big).unwrap();
        ch.send_datagram(b"tail").unwrap();
        ch.tick(now, &mut |_| false); // refuse once, then drain
        let mut delivered = Vec::new();
        for _ in 0..3 {
            ch.tick(now, &mut |sample| {
                assert!(sample.len() <= MAX_PAYLOAD_SIZE, "oversize sample: {}", sample.len());
                let body = &sample[EPOCH_HDR_LEN..];
                if let Some(batch) = split_datagram_batch_payload(body) {
                    for packet in batch {
                        delivered.push(split_datagram_payload(packet).unwrap().to_vec());
                    }
                } else if let Some(data) = split_datagram_payload(body) {
                    delivered.push(data.to_vec());
                }
                true
            });
        }
        assert_eq!(delivered, [big, b"tail".to_vec()]);
    }
}

#[test]
fn same_route_load_with_repeatable_backpressure() {
    use std::time::Duration;
    const INPUT_TICKS: usize = 90;
    const PER_TICK: usize = 8;
    const BYTES: usize = 1200;
    let start = Instant::now();
    let mut ch = channel(start);
    let mut delays = Vec::new();
    let mut high_water = 0;
    let mut ticks_used = 0;
    for tick in 0..INPUT_TICKS + 3 {
        if tick < INPUT_TICKS {
            for j in 0..PER_TICK {
                let mut data = [0; BYTES];
                let seq = (tick * PER_TICK + j) as u32;
                data[..4].copy_from_slice(&seq.to_be_bytes());
                ch.send_datagram(&data).unwrap();
            }
        }
        let queued = (tick + 1).min(INPUT_TICKS) * PER_TICK - delays.len();
        high_water = high_water.max(queued);
        ch.tick(start + Duration::from_nanos(tick as u64 * 1_000_000_000 / 30), &mut |sample| {
            if tick % 5 == 4 { return false; }
            let mut receive = |packet: &[u8]| {
                let data = split_datagram_payload(packet).unwrap();
                let seq = u32::from_be_bytes(data[..4].try_into().unwrap()) as usize;
                assert_eq!(seq, delays.len());
                assert_eq!(data.len(), BYTES);
                delays.push(tick - seq / PER_TICK);
            };
            let body = &sample[EPOCH_HDR_LEN..];
            if let Some(batch) = split_datagram_batch_payload(body) {
                for packet in batch { receive(packet); }
            } else if body.starts_with(&DATAGRAM_MAGIC) {
                receive(body);
            }
            true
        });
        ticks_used = tick + 1;
        if delays.len() == INPUT_TICKS * PER_TICK { break; }
    }
    assert_eq!(delays.len(), INPUT_TICKS * PER_TICK);
    delays.sort_unstable();
    println!("fixed 30 Hz sink: accepted={} payload_B={} ticks={} peak_outstanding={} p95_delay_ticks={} max_delay_ticks={} goodput_Mbps={:.3}",
        delays.len(), BYTES, ticks_used, high_water, delays[(delays.len() * 95).div_ceil(100) - 1],
        delays.last().unwrap(), (delays.len() * BYTES * 8 * 30) as f64 / (ticks_used * 1_000_000) as f64);
}

// Compare short, same-peer bursts that cross several OLUB size boundaries.
// Stock is an observation baseline: report its missing/reordered datagrams as well.
#[test]
#[ignore = "opt-in simulated burst comparison"]
fn same_peer_burst() {
    use std::time::Duration;
    const BYTES: usize = 1200;
    for count in [128usize, 512, 1024] {
        for refuse_first in [false, true] {
            let start = Instant::now();
            let mut ch = channel(start);
            for seq in 0..count {
                let mut payload = [0; BYTES];
                payload[..4].copy_from_slice(&(seq as u32).to_be_bytes());
                ch.send_datagram(&payload).unwrap();
            }
            let mut seen = vec![false; count];
            let mut wait = Vec::new();
            let mut inversions = 0;
            let mut last = None;
            let mut reject = refuse_first;
            for tick in 0..count {
                let before = wait.len();
                ch.tick(start + Duration::from_nanos(tick as u64 * 1_000_000_000 / 30), &mut |sample| {
                    let body = &sample[EPOCH_HDR_LEN..];
                    if body.is_empty() { return true; }
                    if reject { reject = false; return false; }
                    let mut record = |packet: &[u8]| {
                        let data = split_datagram_payload(packet).unwrap();
                        let seq = u32::from_be_bytes(data[..4].try_into().unwrap()) as usize;
                        assert!(seq < count && !seen[seq] && data.len() == BYTES);
                        seen[seq] = true;
                        if last.is_some_and(|prev| prev > seq) { inversions += 1; }
                        last = Some(seq);
                        wait.push(tick);
                    };
                    if let Some(batch) = split_datagram_batch_payload(body) {
                        for packet in batch { record(packet); }
                    } else { record(body); }
                    true
                });
                if before == wait.len() && tick > 0 { break; }
            }
            assert!(!wait.is_empty());
            let missing = count - wait.len();
            println!("burst={} refuse_once={} missing={} inversions={} p95_ticks={} last_tick={}",
                count, refuse_first, missing, inversions, wait[(wait.len() * 95).div_ceil(100) - 1],
                wait.last().unwrap());
            if std::env::var_os("VPNFLOW_EXPECT_FIFO").is_some() {
                assert_eq!((missing, inversions), (0, 0));
            }
        }
    }
}
