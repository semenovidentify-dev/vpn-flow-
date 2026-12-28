#!/usr/bin/env python3
"""35.7.2 YT: narrow sequential DNS backport inspired by d402ec1204f0.

The full upstream resolver racing rewrite is intentionally not imported. Keep the
exact 343 partial-family patch, current endpoint list, packet budgets, and
existing normal path. Only explicit authenticated-by-connected-socket,
question-matching A/AAAA SERVFAIL or REFUSED uses one existing alternate.
"""
from pathlib import Path
import importlib.util
import subprocess
import sys

PIN = "3c1e17bc4ce02035db23ed578fc81af73b8adbfb"
PATH = "olc/olc-net/src/resolver.rs"

def one(s, a, b):
    assert s.count(a) == 1, (a[:100], s.count(a))
    return s.replace(a,b,1)

def apply(root, partial):
    root, partial = Path(root), Path(partial)
    p = root / PATH
    assert subprocess.check_output(["git","rev-parse","HEAD"], cwd=root, text=True).strip() == PIN
    spec = importlib.util.spec_from_file_location("partial", partial / "prepare_partial_family.py")
    old343 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(old343)
    pristine = subprocess.check_output(["git","show",f"{PIN}:{PATH}"], cwd=root).decode()
    expected = one(pristine, old343.OLD, old343.NEW) + (partial / "partial_family_tests.rs").read_text()
    raw = p.read_text()
    assert raw == expected, "Resolver effective source differs from pinned 343 chain; refusing blind overlay."
    s = raw
    s = one(s, """//! - it is not a rotation: every query goes to the preferred server, which
//!   moves on only when a query to it goes unanswered; any answer, NXDOMAIN
//!   included, is an answer;""", """//! - the preferred server is asked alone. For an address query only, a
//!   matching REFUSED or SERVFAIL permits one sequential existing alternate.
//!   NXDOMAIN is an answer, and SERVFAIL alone never changes preference. A
//!   working alternate following REFUSED may become preferred.
//!   The silent-server ring and original timeout budgets are unchanged;""")
    s = one(s, """    async fn dial(&self) -> io::Result<(UdpSocket, usize)> {
        let count = self.servers.len();
        let start = self.preferred.load(Ordering::Relaxed) % count;
        let mut first: Option<io::Error> = None;
        for i in 0..count {""", """    async fn dial(&self, after: Option<usize>) -> io::Result<(UdpSocket, usize)> {
        let count = self.servers.len();
        let start = after.map_or_else(
            || self.preferred.load(Ordering::Relaxed) % count,
            |idx| (idx + 1) % count,
        );
        let mut first: Option<io::Error> = None;
        for i in 0..count.saturating_sub(usize::from(after.is_some())) {""")
    s = one(s, """    async fn ask(&self, query: &[u8], buf: &mut [u8]) -> io::Result<usize> {
        let (sock, idx) = self.dial().await?;""", """    async fn ask(&self, query: &[u8], buf: &mut [u8], after: Option<usize>) -> io::Result<(usize, usize)> {
        let (sock, idx) = self.dial(after).await?;""")
    s = one(s, """                Ok(n)
            }
            Ok(Err(e)) => Err(e),""", """                Ok((n, idx))
            }
            Ok(Err(e)) => Err(e),""")
    s = one(s, """    }
}

struct Waiting<'a> {""", """    }

    fn prefer_after_refused(&self, original: usize, working: usize) {
        let _ = self.preferred.compare_exchange(
            original, working, Ordering::Relaxed, Ordering::Relaxed,
        );
    }
}

struct Waiting<'a> {""")
    s = one(s, """    /// silence moves it on, and the query is not retried here, since the
    /// resolver that sent it will.""", """    /// silence moves it on. An explicit matching address SERVFAIL or REFUSED
    /// permits one sequential alternate, inside the original query budget.""")
    s = one(s, """        let n = ring
            .ask(query, &mut buf)
            .await
            .map_err(|e| io::Error::new(e.kind(), format!("read answer: {e}")))?;
        buf.truncate(n);
        Ok(buf)""", """        let deadline = Instant::now() + QUERY_TIMEOUT;
        let (n, idx) = ring
            .ask(query, &mut buf, None)
            .await
            .map_err(|e| io::Error::new(e.kind(), format!("read answer: {e}")))?;
        buf.truncate(n);
        let refused = buf.get(3).map(|b| b & 0x0f);
        if matches!(refused, Some(RCODE_SERVFAIL | RCODE_REFUSED))
            && ring.servers.len() > 1 && Instant::now() < deadline
            && address_response_code(query, &buf) == refused
        {
            // Allocate an alternate response buffer only on a verified error.
            // Dropping the future closes its socket; no background tasks.
            let mut other = vec![0u8; ANSWER_BUFFER];
            if let Ok(Ok((n, working))) = tokio::time::timeout_at(
                deadline, ring.ask(query, &mut other, Some(idx))
            ).await {
                other.truncate(n);
                if acceptable_address_response(query, &other) {
                    if refused == Some(RCODE_REFUSED) {
                        ring.prefer_after_refused(idx, working);
                    }
                    return Ok(other);
                }
            }
        }
        Ok(buf)""")
    s = one(s, """    let mut passed = 0;
    while attempts < ATTEMPTS {""", """    let mut passed = 0;
    // The existing second attempt, rather than a new retry loop, tries
    // an alternate after a validated explicit address failure.
    let mut alternate: Option<(usize, bool)> = None;
    while attempts < ATTEMPTS {""")
    s = one(s, """        match ring.ask(&q, &mut buf).await {
            Ok(n) => {
                let msg = &buf[..n];""", """        let fallback = alternate.take();
        match ring.ask(&q, &mut buf, fallback.map(|(idx, _)| idx)).await {
            Ok((n, idx)) => {
                let msg = &buf[..n];
                let raw_rcode = msg.get(3).map(|b| b & 0x0f);
                let rcode = if fallback.is_some() || matches!(raw_rcode, Some(RCODE_SERVFAIL | RCODE_REFUSED)) {
                    address_response_code(&q, msg)
                } else { None };
                if let Some((original, true)) = fallback {
                    if matches!(rcode, Some(0 | RCODE_NXDOMAIN))
                        && parse_answer(msg, id, qtype).is_some()
                    {
                        ring.prefer_after_refused(original, idx);
                    }
                }""")
    s = one(s, """                    Some(RCODE_SERVFAIL | RCODE_REFUSED) => {
                        last = io::Error::other("server misbehaving");
                        continue;
                    }""", """                    Some(RCODE_SERVFAIL | RCODE_REFUSED) => {
                        last = io::Error::other("server misbehaving");
                        if fallback.is_none() && ring.servers.len() > 1
                            && matches!(rcode, Some(RCODE_SERVFAIL | RCODE_REFUSED))
                        {
                            alternate = Some((idx, rcode == Some(RCODE_REFUSED)));
                        }
                        continue;
                    }""")
    s = one(s, """                if e.kind() == io::ErrorKind::TimedOut && passed + 1 < ring.servers.len() {""", """                if fallback.is_none() && e.kind() == io::ErrorKind::TimedOut && passed + 1 < ring.servers.len() {""")
    s = one(s, """const RCODE_SERVFAIL: u8 = 2;""", """// The upstream address-only rule plus strict wire matching. Do not retry
// on a mismatched ID/question, non-IN data, or non-address queries. The
// narrower check may decline a retry, but it does not change the original
// response or broaden the configured server list.
fn address_response_code(query: &[u8], answer: &[u8]) -> Option<u8> {
    if query.len() < 12 || answer.len() < 12
        || query[2] & 0xf8 != 0 || answer[2] & 0xf8 != 0x80
        || answer[2] & 0x02 != 0
        || query[..2] != answer[..2]
        || query[4..6] != [0, 1] || answer[4..6] != [0, 1]
    {
        return None;
    }
    let qe = skip_name(query, 12)?.checked_add(4)?;
    let ae = skip_name(answer, 12)?.checked_add(4)?;
    if query.get(12..qe)? != answer.get(12..ae)? {
        return None;
    }
    let tail = query.get(qe - 4..qe)?;
    if !matches!(u16::from_be_bytes([tail[0], tail[1]]), TYPE_A | TYPE_AAAA)
        || tail[2..4] != [0, 1]
    {
        return None;
    }
    Some(answer[3] & 0x0f)
}

fn acceptable_address_response(query: &[u8], answer: &[u8]) -> bool {
    if !matches!(address_response_code(query, answer), Some(0 | RCODE_NXDOMAIN)) {
        return false;
    }
    let Some(tail) = skip_name(query, 12).and_then(|at| query.get(at..at+2)) else { return false; };
    parse_answer(answer, u16::from_be_bytes([query[0],query[1]]), u16::from_be_bytes([tail[0],tail[1]])).is_some()
}

const RCODE_SERVFAIL: u8 = 2;""")
    # Healthy query never schedules a second socket, and no new spawn/interval.
    assert s.count("tokio::spawn(") == raw.count("tokio::spawn(")
    assert s.count("tokio::time::interval(") == raw.count("tokio::time::interval(")
    assert old343.NEW in s and (partial / "partial_family_tests.rs").read_text() in s
    fixture = Path(__file__).with_name("dns371_tests.rs").read_text()
    p.write_text(s + "\n" + fixture)
    print("OBHODUS_371_DNS_SOURCE PASS: existing resolver patch, tests, and budgets preserved")

if __name__ == "__main__":
    assert len(sys.argv) == 3 and not sys.flags.optimize
    apply(sys.argv[1], sys.argv[2])
