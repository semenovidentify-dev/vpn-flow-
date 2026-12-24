

// Synthetic loopback only. No real DNS names, routes, or keys.
#[cfg(test)]
mod pixel342_partial_family_audit {
    use super::*;
    use std::sync::Arc;
    use std::sync::atomic::{AtomicUsize, Ordering};
    use tokio::net::UdpSocket;

    #[derive(Clone, Copy)]
    enum Mode { AOnly, AaaaOnly, Both, Silent, Empty }

    struct Server {
        addr: String,
        count: Arc<AtomicUsize>,
        job: tokio::task::JoinHandle<()>,
    }
    const V4: [u8; 4] = [192, 0, 2, 1];
    const V6: [u8; 16] = [0x20,1,0x0d,0xb8,0,0,0,0,0,0,0,0,0,0,0,1];

    impl Server {
        async fn start(mode: Mode) -> Self {
            let sock = UdpSocket::bind("127.0.0.1:0").await.unwrap();
            let addr = sock.local_addr().unwrap().to_string();
            let count = Arc::new(AtomicUsize::new(0));
            let counter = count.clone();
            let job = tokio::spawn(async move {
                let mut buf = [0u8; 512];
                while let Ok((n, from)) = sock.recv_from(&mut buf).await {
                    if n < 16 { continue; }
                    counter.fetch_add(1, Ordering::SeqCst);
                    let q = &buf[..n];
                    let ty = u16::from_be_bytes([q[n - 4], q[n - 3]]);
                    let mut r = q.to_vec();
                    r[2] |= 0x80;
                    let data: &[u8] = match (mode, ty) {
                        (Mode::AOnly | Mode::Both, TYPE_A) => &V4,
                        (Mode::AaaaOnly | Mode::Both, TYPE_AAAA) => &V6,
                        (Mode::Empty, _) => &[],
                        _ => continue,
                    };
                    if !data.is_empty() {
                        r[7] = 1;
                        r.extend_from_slice(&[0xc0, 12]);
                        r.extend_from_slice(&ty.to_be_bytes());
                        r.extend_from_slice(&[0, 1, 0, 0, 0, 60]);
                        r.extend_from_slice(&(data.len() as u16).to_be_bytes());
                        r.extend_from_slice(data);
                    }
                    let _ = sock.send_to(&r, from).await;
                }
            });
            Self { addr, count, job }
        }

        fn asked(&self) -> usize { self.count.load(Ordering::SeqCst) }
    }
    impl Drop for Server { fn drop(&mut self) { self.job.abort() } }

    async fn pair(mode: Mode) -> (Server, Server, Resolver) {
        let a = Server::start(mode).await;
        let b = Server::start(mode).await;
        let r = Resolver::without_system(&format!("{},{}", a.addr, b.addr));
        (a, b, r)
    }

    #[tokio::test]
    async fn pixel342_a_survives_silent_aaaa() {
        let (_a, _b, r) = pair(Mode::AOnly).await;
        let at = Instant::now();
        let got = r.lookup("family.test").await;
        println!("PARTIAL_DNS_A elapsed_ms={} result={:?}", at.elapsed().as_millis(), got);
        assert!(at.elapsed() <= CONFIGURED_LOOKUP_BUDGET + Duration::from_secs(1));
        assert_eq!(got.unwrap(), vec![IpAddr::V4(Ipv4Addr::from(V4))]);
    }

    #[tokio::test]
    async fn pixel342_aaaa_survives_silent_a() {
        let (_a, _b, r) = pair(Mode::AaaaOnly).await;
        let at = Instant::now();
        let got = r.lookup("family.test").await;
        println!("PARTIAL_DNS_AAAA elapsed_ms={} result={:?}", at.elapsed().as_millis(), got);
        assert!(at.elapsed() <= CONFIGURED_LOOKUP_BUDGET + Duration::from_secs(1));
        assert_eq!(got.unwrap(), vec![IpAddr::V6(Ipv6Addr::from(V6))]);
    }

    #[tokio::test]
    async fn pixel342_full_ipv4_first() {
        let (_a, _b, r) = pair(Mode::Both).await;
        assert_eq!(r.lookup("family.test").await.unwrap(), vec![
            IpAddr::V4(Ipv4Addr::from(V4)), IpAddr::V6(Ipv6Addr::from(V6))
        ]);
    }

    #[tokio::test]
    async fn pixel342_empty_is_not_success() {
        let (_a, _b, r) = pair(Mode::Empty).await;
        assert!(r.lookup("family.test").await.is_err());
    }

    #[tokio::test]
    async fn pixel342_silence_stays_bounded() {
        let (a, b, r) = pair(Mode::Silent).await;
        let at = Instant::now();
        assert!(r.lookup("family.test").await.is_err());
        assert!(at.elapsed() <= CONFIGURED_LOOKUP_BUDGET + Duration::from_secs(1));
        assert!(a.asked() + b.asked() <= 6);
    }

    #[tokio::test]
    async fn pixel342_cancellation_no_detached_queries() {
        let (a, b, r) = pair(Mode::Silent).await;
        // Allow both initial queries; cancel before per-query timeout.
        assert!(tokio::time::timeout(Duration::from_millis(250), r.lookup("family.test")).await.is_err());
        // timeout owns and drops the underlying future on elapsed.
        let before = a.asked() + b.asked();
        assert_eq!(before, 2);
        // No detached worker can retry after the lookup is cancelled.
        tokio::time::sleep(QUERY_TIMEOUT + Duration::from_millis(500)).await;
        assert_eq!(a.asked() + b.asked(), before);
    }
}
