"""Host-only replay of concurrent UDP admissions. Never modifies the compiled client.
Use the actual try/open methods, the flow table and real loopback sockets. Replace
the reader's weak owner (no replies in the fixture) and add a dial barrier. Always
restore the source bytes before any release build.
"""
import os
from pathlib import Path
import subprocess
import sys

p = Path("olc/olc-client/src/udp.rs")
orig = p.read_bytes()
source = orig.decode()
start = source.index("    async fn try_direct_udp(")
end = source.index("    /// Starts the run's one idle-flow sweeper.", start)
body = source[start:end]
before = sys.argv[1] == "before"
assert sys.argv[1] in ("before", "after")
assert ("assoc.is_cancelled()" in body) == (not before)
assert body.count("Arc::downgrade(self)") == body.count("let remote = match dialed.await") == 1
body = body.replace("Arc::downgrade(self)", "std::sync::Weak::<Inner>::new()")
body = body.replace("let remote = match dialed.await", """
        self.gate.wait().await;
        if self.cancel { assoc.cancel(); }
        let remote = match dialed.await""")
test = r"""
#[cfg(test)]
mod audit1111_udp_concurrency {
    use super::*;
    struct Probe {
        rules: Option<crate::direct::Rules>,
        flows: Flows,
        gate: tokio::sync::Barrier,
        cancel: bool,
    }

    impl Probe {
__BODY__
    }

    #[tokio::test]
    async fn bounded_table_and_cancelled_dial() {
        let baseline = std::env::var("AUDIT_PHASE").unwrap() == "before";
        for cancel in [false, true] {
            let count = if cancel { 1usize } else { 32usize };
            let receiver = UdpSocket::bind("127.0.0.1:0").await.unwrap();
            let target = receiver.local_addr().unwrap();
            let p = Arc::new(Probe {
                rules: crate::direct::Rules::parse(&["127.0.0.1/32"]).unwrap(),
                flows: Flows::new(4),
                gate: tokio::sync::Barrier::new(count),
                cancel,
            });
            let stop = CancellationToken::new();
            let mut work = Vec::new();
            for owner in 1..=count {
                let p = p.clone();
                let assoc = stop.child_token();
                work.push(tokio::spawn(async move {
                    let dg = Datagram { host: b"127.0.0.1".to_vec(), port: target.port(), payload: b"lab" };
                    let (tx, _rx) = mpsc::channel(1);
                    let reply = Reply::Fwd {
                        tx, bytes: FwdBytes::new(ByteBudget::process()), to: Addr::V4(Ipv4Addr::LOCALHOST), to_port: 1,
                    };
                    assert!(p.try_direct_udp(owner as u64, target, &reply, &dg, &assoc).await);
                }));
            }
            tokio::time::timeout(std::time::Duration::from_secs(8), async {
                for task in work { task.await.unwrap(); }
            }).await.unwrap();
            let admitted = p.flows.lock().direct.len();
            stop.cancel();
            println!("DIRECT_UDP_RACE baseline={baseline} cancelled={cancel} concurrent={count} cap=4 inserted={admitted}");
            assert_eq!(admitted, if baseline { count } else if cancel { 0 } else { 4 });
        }
    }
}
""".replace("__BODY__", body)
try:
    p.write_text(source + test)
    subprocess.run(["cargo", "+1.96.0", "test", "--locked", "-p", "olc-client", "--lib",
                    "audit1111_udp_concurrency", "--", "--nocapture", "--test-threads=1"],
                   env={**os.environ, "AUDIT_PHASE": sys.argv[1]}, check=True)
finally:
    p.write_bytes(orig)
