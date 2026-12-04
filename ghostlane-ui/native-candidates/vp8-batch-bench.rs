// Host-only experiment; copied into the pinned upstream crate's integration tests.
// Never linked into the Android APK.
use olc_vp8channel::wire::{datagram_frame, epoch_header, MAX_PAYLOAD_SIZE};
use olc_vp8channel::writer::Writer;
use std::{collections::VecDeque, hint::black_box, time::Instant};

#[test]
#[ignore = "opt-in release-mode microbenchmark; not a device power measurement"]
fn batch_capacity_benchmark() {
    const ROUNDS: usize = 15;
    const BATCHES: usize = 512;
    let h = epoch_header(1, 2, 9);
    for &(count, bytes) in &[(1usize, 64usize), (2, 64), (4, 256), (8, 1200), (32, 1200), (43, 1400)] {
        let template = datagram_frame(&h, &vec![7; bytes]).unwrap();
        let mut results = Vec::new();
        let mut reserved = 0usize;
        let mut emitted = 0usize;
        for round in 0..=ROUNDS {
            // Queue allocation and construction are deliberately outside timing.
            let mut work: Vec<_> = (0..BATCHES)
                .map(|_| (template.clone(), VecDeque::from(vec![template.clone(); count - 1])))
                .collect();
            let mut writer = Writer::new(1_000_000_000 / 60);
            let start = Instant::now();
            let mut capacity = 0usize;
            let mut length = 0usize;
            for (first, queue) in &mut work {
                let sample = writer.batch_datagram_sample_from(queue, std::mem::take(first), 64);
                capacity += sample.capacity();
                length += sample.len();
                black_box(&sample);
                assert!(queue.is_empty());
                assert!(writer.pending_datagram().is_none());
                assert!(sample.len() <= MAX_PAYLOAD_SIZE);
            }
            let elapsed = start.elapsed().as_nanos() / BATCHES as u128;
            if round != 0 {
                results.push(elapsed);
                reserved = capacity / BATCHES;
                emitted = length / BATCHES;
            }
        }
        results.sort_unstable();
        println!("batch={} payload={} median_ns={} min_ns={} max_ns={} reserved_bytes={} wire_bytes={}",
            count, bytes, results[ROUNDS / 2], results[0], results[ROUNDS - 1], reserved, emitted);
    }
}
