//! Staged 307 host-only mixed workload. Not a real VPN or Pixel benchmark.
//! Run each worker count in a separate process, compare repeated distributions.
use ghostlane_runtime::runtime::{self, Profile};
use std::sync::{Arc, atomic::{AtomicBool, Ordering}};
use std::time::{Duration, Instant};
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};

fn percentile(values: &mut [u128], p: usize) -> u128 {
    values.sort_unstable();
    values[(values.len() * p / 100).min(values.len() - 1)]
}

#[test]
fn pixel307_switch_under_bulk() {
    let workers: usize = std::env::var("VPNFLOW_WORKERS").unwrap().parse().unwrap();
    assert!([2, 3, 4, 6].contains(&workers));
    let mode = std::env::var("VPNFLOW_SWITCH_MODE").unwrap();
    let paced = match mode.as_str() { "paced" => true, "saturated" => false, _ => panic!("unknown mode") };
    runtime::configure(Profile { workers, ..Profile::host() }).unwrap();
    let h = runtime::handle().unwrap();
    assert_eq!(h.metrics().num_workers(), workers);
    let metrics = h.metrics();
    let busy_before: u128 = (0..workers).map(|i| metrics.worker_total_busy_duration(i).as_nanos()).sum();
    let parks_before: u64 = (0..workers).map(|i| metrics.worker_park_count(i)).sum();
    let began = Instant::now();
    let (mut connect, mut first_byte, bulk_bytes) = h.block_on(async {
        tokio::time::timeout(Duration::from_secs(30), async {
            const BULK: usize = 4;
            const BURSTS: usize = 10;
            const SHORT: usize = 8;
            let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
            let addr = listener.local_addr().unwrap();
            let accept = tokio::spawn(async move {
                let mut handlers = Vec::new();
                for _ in 0..(BULK + BURSTS * SHORT) {
                    let (mut s, _) = listener.accept().await.unwrap();
                    s.set_nodelay(true).unwrap();
                    handlers.push(tokio::spawn(async move {
                        let mut buf = vec![0u8; 16384];
                        loop {
                            let n = s.read(&mut buf).await.unwrap();
                            if n == 0 { break; }
                            s.write_all(&buf[..n]).await.unwrap();
                        }
                    }));
                }
                for handler in handlers { handler.await.unwrap(); }
            });
            let stop = Arc::new(AtomicBool::new(false));
            let (ready_tx, mut ready_rx) = tokio::sync::mpsc::channel(BULK);
            let mut bulk = Vec::new();
            for id in 0..BULK {
                let stop = stop.clone();
                let ready = ready_tx.clone();
                bulk.push(tokio::spawn(async move {
                    let mut s = TcpStream::connect(addr).await.unwrap();
                    s.set_nodelay(true).unwrap();
                    let tx = vec![id as u8; 16384];
                    let mut rx = vec![0u8; tx.len()];
                    let mut n = 0u64;
                    s.write_all(&tx).await.unwrap();
                    s.read_exact(&mut rx).await.unwrap();
                    assert_eq!(tx, rx);
                    n += 2 * tx.len() as u64;
                    ready.send(()).await.unwrap();
                    while !stop.load(Ordering::Relaxed) {
                        if paced { tokio::time::sleep(Duration::from_millis(40)).await; }
                        if stop.load(Ordering::Relaxed) { break; }
                        s.write_all(&tx).await.unwrap();
                        s.read_exact(&mut rx).await.unwrap();
                        assert_eq!(tx, rx);
                        n += 2 * tx.len() as u64;
                    }
                    s.shutdown().await.unwrap();
                    n
                }));
            }
            drop(ready_tx);
            for _ in 0..BULK { ready_rx.recv().await.unwrap(); }
            let mut connect = Vec::new();
            let mut first_byte = Vec::new();
            for burst in 0..BURSTS {
                let mut tasks = Vec::new();
                for id in 0..SHORT {
                    tasks.push(tokio::spawn(async move {
                        let start = Instant::now();
                        let mut s = TcpStream::connect(addr).await.unwrap();
                        let connected = start.elapsed().as_micros();
                        s.set_nodelay(true).unwrap();
                        let tx = [burst as u8, id as u8, 77, 91];
                        let mut rx = [0u8; 4];
                        s.write_all(&tx).await.unwrap();
                        s.read_exact(&mut rx).await.unwrap();
                        assert_eq!(tx, rx);
                        let first = start.elapsed().as_micros();
                        s.shutdown().await.unwrap();
                        (connected, first)
                    }));
                }
                for task in tasks {
                    let (c, f) = task.await.unwrap();
                    connect.push(c);
                    first_byte.push(f);
                }
                tokio::time::sleep(Duration::from_millis(30)).await;
            }
            stop.store(true, Ordering::Relaxed);
            let mut bytes = 0u64;
            for task in bulk { bytes += task.await.unwrap(); }
            accept.await.unwrap();
            assert_eq!(first_byte.len(), BURSTS * SHORT);
            assert!(bytes > 0);
            (connect, first_byte, bytes)
        }).await.expect("mixed workload timed out")
    });
    let busy_after: u128 = (0..workers).map(|i| metrics.worker_total_busy_duration(i).as_nanos()).sum();
    let parks_after: u64 = (0..workers).map(|i| metrics.worker_park_count(i)).sum();
    println!("PIXEL307_SWITCH mode={} workers={} n={} connect_p95_us={} first_p50_us={} first_p95_us={} first_p99_us={} bulk_bytes={} elapsed_us={} busy_ns={} parks={}",
        mode, workers, first_byte.len(), percentile(&mut connect, 95),
        percentile(&mut first_byte, 50), percentile(&mut first_byte, 95),
        percentile(&mut first_byte, 99), bulk_bytes, began.elapsed().as_micros(),
        busy_after.saturating_sub(busy_before), parks_after.saturating_sub(parks_before));
}
