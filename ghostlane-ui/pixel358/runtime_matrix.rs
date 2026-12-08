//! Host-only test of the actual shared runtime's scheduling shape.
//! Each worker count runs in a separate process. Not a Pixel power benchmark.
use ghostlane_runtime::runtime::{self, Profile};
use std::time::{Duration, Instant};
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};
use tokio::runtime::Handle;

fn snapshot(h: &Handle) -> (u128, u64) {
    let m = h.metrics();
    let busy = (0..m.num_workers()).map(|i| m.worker_total_busy_duration(i).as_nanos()).sum();
    let parks = (0..m.num_workers()).map(|i| m.worker_park_count(i)).sum();
    (busy, parks)
}

#[test]
fn shared_runtime_matrix_loopback() {
    let workers: usize = std::env::var("VPNFLOW_WORKERS").unwrap().parse().unwrap();
    assert!([2, 3, 4, 6].contains(&workers));
    let profile = if workers == 2 { Profile::android_lab() } else { Profile { workers, ..Profile::host() } };
    assert_eq!(profile.workers, workers);
    runtime::configure(profile).unwrap();
    let h = runtime::handle().unwrap();
    assert_eq!(runtime::built(), Some(profile));
    assert_eq!(h.metrics().num_workers(), workers);
    assert_eq!(runtime::handle().unwrap().id(), h.id());
    assert_eq!(runtime::configure(Profile { workers: 1, ..profile }), Err(profile));
    // Let startup activity settle; read cumulative metrics on demand only.
    std::thread::sleep(Duration::from_millis(100));
    let idle_start = snapshot(&h);
    std::thread::sleep(Duration::from_millis(500));
    let idle_end = snapshot(&h);

    const CLIENTS: usize = 4;
    const ROUNDS: usize = 64;
    const BLOCK: usize = 4096;
    let before = snapshot(&h);
    let began = Instant::now();
    let samples = h.block_on(async {
        tokio::time::timeout(Duration::from_secs(15), async {
            let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
            let addr = listener.local_addr().unwrap();
            let accept = tokio::spawn(async move {
                let mut handlers = Vec::new();
                for _ in 0..CLIENTS {
                    let (mut socket, _) = listener.accept().await.unwrap();
                    socket.set_nodelay(true).unwrap();
                    handlers.push(tokio::spawn(async move {
                        let mut buf = vec![0u8; BLOCK];
                        for _ in 0..ROUNDS {
                            socket.read_exact(&mut buf).await.unwrap();
                            socket.write_all(&buf).await.unwrap();
                        }
                    }));
                }
                for task in handlers { task.await.unwrap(); }
            });
            let mut clients = Vec::new();
            for client in 0..CLIENTS {
                clients.push(tokio::spawn(async move {
                    let mut socket = TcpStream::connect(addr).await.unwrap();
                    socket.set_nodelay(true).unwrap();
                    let mut tx = vec![client as u8; BLOCK];
                    let mut rx = vec![0u8; BLOCK];
                    let mut latency = Vec::with_capacity(ROUNDS);
                    for i in 0..ROUNDS {
                        tx[0] = i as u8;
                        let at = Instant::now();
                        socket.write_all(&tx).await.unwrap();
                        socket.read_exact(&mut rx).await.unwrap();
                        assert_eq!(tx, rx);
                        latency.push(at.elapsed().as_micros());
                    }
                    latency
                }));
            }
            let mut all = Vec::new();
            for task in clients { all.extend(task.await.unwrap()); }
            accept.await.unwrap();
            all
        }).await.expect("loopback workload timed out")
    });
    let elapsed = began.elapsed();
    let after = snapshot(&h);
    let mut samples = samples;
    samples.sort_unstable();
    assert_eq!(samples.len(), CLIENTS * ROUNDS);
    let until = Instant::now() + Duration::from_secs(2);
    while runtime::alive_tasks() != Some(0) && Instant::now() < until {
        std::thread::sleep(Duration::from_millis(5));
    }
    assert_eq!(runtime::alive_tasks(), Some(0));
    println!("RUNTIME_MATRIX workers={} idle_busy_ns={} idle_park_cycles={} elapsed_us={} load_busy_ns={} load_park_cycles={} echo_p50_us={} echo_p95_us={} roundtrips={} payload_bytes={}",
        workers, idle_end.0.saturating_sub(idle_start.0), idle_end.1.saturating_sub(idle_start.1),
        elapsed.as_micros(), after.0.saturating_sub(before.0), after.1.saturating_sub(before.1),
        samples[samples.len()/2], samples[(samples.len()*95/100).min(samples.len()-1)],
        samples.len(), 2 * CLIENTS * ROUNDS * BLOCK);
}
