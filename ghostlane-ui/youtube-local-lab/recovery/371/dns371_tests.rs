// Loopback-only regression and request-count/latency measurements.
// No real network, DNS records, room credentials or external endpoints.
#[cfg(test)]
mod dns371 {
    use super::*;
    use std::sync::atomic::{AtomicUsize, Ordering};
    use tokio::net::UdpSocket;

    #[derive(Clone, Copy)]
    enum Answer { Ip, Refused, Failed, Nx, WrongId, Silent }

    struct Server {
        address: String,
        count: Arc<AtomicUsize>,
        job: tokio::task::JoinHandle<()>,
    }
    impl Server {
        async fn start(mode: Answer) -> Self {
            let sock = UdpSocket::bind("127.0.0.1:0").await.unwrap();
            let address = sock.local_addr().unwrap().to_string();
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
                    match mode {
                        Answer::Silent => continue,
                        Answer::Refused => r[3] = (r[3] & 0xf0) | RCODE_REFUSED,
                        Answer::Failed => r[3] = (r[3] & 0xf0) | RCODE_SERVFAIL,
                        Answer::Nx => r[3] = (r[3] & 0xf0) | RCODE_NXDOMAIN,
                        Answer::WrongId => r[0] ^= 0x80,
                        Answer::Ip => {
                            let data: &[u8] = match ty {
                                TYPE_A => &[192, 0, 2, 1],
                                TYPE_AAAA => &[0x20,1,0x0d,0xb8,0,0,0,0,0,0,0,0,0,0,0,1],
                                _ => &[],
                            };
                            if !data.is_empty() {
                                r[7] = 1;
                                r.extend_from_slice(&[0xc0, 12]);
                                r.extend_from_slice(&ty.to_be_bytes());
                                r.extend_from_slice(&[0, 1, 0, 0, 0, 60]);
                                r.extend_from_slice(&(data.len() as u16).to_be_bytes());
                                r.extend_from_slice(data);
                            }
                        }
                    }
                    let _ = sock.send_to(&r, from).await;
                }
            });
            Self { address, count, job }
        }

        fn asked(&self) -> usize { self.count.load(Ordering::SeqCst) }
    }
    impl Drop for Server { fn drop(&mut self) { self.job.abort() } }

    async fn pair(a: Answer, b: Answer) -> (Server, Server, Resolver) {
        let a = Server::start(a).await;
        let b = Server::start(b).await;
        let r = Resolver::without_system(&format!("{},{}", a.address, b.address));
        (a, b, r)
    }
    fn query(ty: u16) -> Vec<u8> { build_query(0x371, "dns371.test", ty).unwrap() }
    fn code(answer: &[u8]) -> u8 { answer[3] & 0x0f }

    #[tokio::test]
    async fn dns371_refusal_uses_one_alternate_and_keeps_working_server() {
        let (a,b,r) = pair(Answer::Refused,Answer::Ip).await;
        let q = query(TYPE_A);
        let got = r.exchange(&q).await.unwrap();
        assert_eq!(parse_answer(&got,0x371,TYPE_A).unwrap(),vec![IpAddr::V4(Ipv4Addr::new(192,0,2,1))]);
        assert_eq!((a.asked(),b.asked()),(1,1));
        assert_eq!(code(&r.exchange(&q).await.unwrap()),0);
        assert_eq!((a.asked(),b.asked()),(1,2));
    }

    #[tokio::test]
    async fn dns371_servfail_is_name_local_and_same_exchange_recovers() {
        let (a,b,r) = pair(Answer::Failed,Answer::Ip).await;
        let q = query(TYPE_AAAA);
        assert_eq!(code(&r.exchange(&q).await.unwrap()),0);
        assert_eq!((a.asked(),b.asked()),(1,1));
        assert_eq!(r.ring().unwrap().preferred.load(Ordering::Relaxed),0);
        assert_eq!(code(&r.exchange(&q).await.unwrap()),0);
        assert_eq!((a.asked(),b.asked()),(2,2));
    }

    #[tokio::test]
    async fn dns371_lookup_recovers_both_families_without_extra_attempts() {
        for failure in [Answer::Refused, Answer::Failed] {
            let (a,b,r) = pair(failure,Answer::Ip).await;
            let at = Instant::now();
            let got = r.lookup("dns371.test").await.unwrap();
            assert_eq!(got.len(),2);
            assert!(got[0].is_ipv4() && got[1].is_ipv6());
            assert!(a.asked() <= 2 && b.asked()==2);
            assert!(a.asked()+b.asked() <= 2 * ATTEMPTS);
            println!("DNS371_LOOKUP elapsed_us={} packets={}",at.elapsed().as_micros(),a.asked()+b.asked());
        }
    }

    #[tokio::test]
    async fn dns371_no_retry_nxdomain_or_non_address() {
        let (a,b,r) = pair(Answer::Nx,Answer::Ip).await;
        assert_eq!(code(&r.exchange(&query(TYPE_A)).await.unwrap()),RCODE_NXDOMAIN);
        assert_eq!((a.asked(),b.asked()),(1,0));
        let (a,b,r) = pair(Answer::Refused,Answer::Ip).await;
        assert_eq!(code(&r.exchange(&query(65)).await.unwrap()),RCODE_REFUSED);
        assert_eq!((a.asked(),b.asked()),(1,0));
    }

    #[tokio::test]
    async fn dns371_keeps_original_error_on_bad_backup() {
        for bad in [Answer::WrongId, Answer::Failed, Answer::Refused] {
            let (a,b,r) = pair(Answer::Refused,bad).await;
            assert_eq!(code(&r.exchange(&query(TYPE_A)).await.unwrap()),RCODE_REFUSED);
            assert_eq!((a.asked(),b.asked()),(1,1));
            assert_eq!(r.ring().unwrap().preferred.load(Ordering::Relaxed),0);
        }
    }

    #[tokio::test]
    async fn dns371_silent_fallback_preserves_deadline_and_no_detached_queries() {
        let (a,b,r) = pair(Answer::Refused,Answer::Silent).await;
        let at=Instant::now();
        assert_eq!(code(&r.exchange(&query(TYPE_A)).await.unwrap()),RCODE_REFUSED);
        assert!(at.elapsed() <= QUERY_TIMEOUT + Duration::from_secs(1));
        assert_eq!((a.asked(),b.asked()),(1,1));
        let (a,b,r) = pair(Answer::Refused,Answer::Silent).await;
        let q = query(TYPE_A);
        assert!(tokio::time::timeout(Duration::from_millis(100), r.exchange(&q)).await.is_err());
        let before=(a.asked(),b.asked());
        assert_eq!(before,(1,1));
        tokio::time::sleep(QUERY_TIMEOUT+Duration::from_millis(100)).await;
        assert_eq!((a.asked(),b.asked()),before);
    }

    #[tokio::test]
    async fn dns371_healthy_path_packet_count_and_latency_sample() {
        // Compare new exchange (incl. response check) with unchanged ask
        // path, alternating samples under the identical loopback conditions.
        let (a,b,r) = pair(Answer::Ip,Answer::Ip).await;
        let ring=r.ring().unwrap();
        let q=query(TYPE_A);
        let mut candidate=Vec::new();
        let mut baseline=Vec::new();
        for _ in 0..100 {
            let at=Instant::now();
            let mut buf=vec![0;ANSWER_BUFFER];
            ring.ask(&q,&mut buf,None).await.unwrap();
            baseline.push(at.elapsed().as_micros());
            let at=Instant::now();
            assert_eq!(code(&r.exchange(&q).await.unwrap()),0);
            candidate.push(at.elapsed().as_micros());
        }
        candidate.sort_unstable();
        baseline.sort_unstable();
        assert_eq!((a.asked(),b.asked()),(200,0));
        println!("DNS371_HEALTHY packets=200 alternate=0 baseline_p50_us={} baseline_p95_us={} candidate_p50_us={} candidate_p95_us={}",
            baseline[50],baseline[95],candidate[50],candidate[95]);
    }
}
