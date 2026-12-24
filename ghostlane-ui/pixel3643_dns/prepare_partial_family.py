#!/usr/bin/env python3
"""Preserve a completed address family at the existing common DNS deadline.

Source-only. The retry ring, per-query timeout, overall budget and DNS parsing
remain unchanged. Validate exact resolver blob before applying.
"""
from pathlib import Path
import subprocess
import sys

RESOLVER = "olc/olc-net/src/resolver.rs"
PIN = "3c1e17bc4ce02035db23ed578fc81af73b8adbfb"
BLOB = "ef8d176d5d45a70a97792df38870eefd65b2144a"

OLD = '''    let both = async {
        let (v4, v6) = tokio::join!(
            lookup_family(ring, host, TYPE_A),
            lookup_family(ring, host, TYPE_AAAA)
        );
        match (v4, v6) {
            (Ok(mut a), Ok(b)) => {
                a.extend(b);
                Ok(a)
            }
            (Ok(a), Err(e)) | (Err(e), Ok(a)) if a.is_empty() => Err(e),
            (Ok(a), Err(_)) | (Err(_), Ok(a)) => Ok(a),
            (Err(e), Err(_)) => Err(e),
        }
    };
    match tokio::time::timeout(CONFIGURED_LOOKUP_BUDGET, both).await {
        Ok(Ok(ips)) if !ips.is_empty() => Ok(ips),
        Ok(Ok(_)) => Err(no_addresses()),
        Ok(Err(e)) => Err(e),
        Err(_) => Err(io::Error::new(io::ErrorKind::TimedOut, "i/o timeout")),
    }'''
NEW = '''    // A silent family can now walk beyond two queries. Retain the completed
    // family if the other reaches the common budget: do not discard an A/AAAA
    // answer which arrived in time. Keep a single deadline and both futures
    // under it; dropping the lookup still cancels the outstanding query.
    let mut v4 = None;
    let mut v6 = None;
    let _ = tokio::time::timeout(CONFIGURED_LOOKUP_BUDGET, async {
        tokio::join!(
            async { v4 = Some(lookup_family(ring, host, TYPE_A).await) },
            async { v6 = Some(lookup_family(ring, host, TYPE_AAAA).await) },
        );
    })
    .await;
    let timed_out = || Err(io::Error::new(io::ErrorKind::TimedOut, "i/o timeout"));
    let combined = match (
        v4.unwrap_or_else(timed_out),
        v6.unwrap_or_else(timed_out),
    ) {
        (Ok(mut a), Ok(b)) => {
            a.extend(b);
            Ok(a)
        }
        (Ok(a), Err(e)) | (Err(e), Ok(a)) if a.is_empty() => Err(e),
        (Ok(a), Err(_)) | (Err(_), Ok(a)) => Ok(a),
        (Err(e), Err(_)) => Err(e),
    };
    match combined {
        Ok(ips) if !ips.is_empty() => Ok(ips),
        Ok(_) => Err(no_addresses()),
        Err(e) => Err(e),
    }'''

def apply(root):
    root = Path(root)
    p = root / RESOLVER
    pin = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    blob = subprocess.check_output(["git", "hash-object", RESOLVER], cwd=root, text=True).strip()
    assert pin == PIN and blob == BLOB, (pin, blob)
    raw = p.read_text()
    assert raw.count(OLD) == 1
    updated = raw.replace(OLD, NEW, 1)
    # No extra query, per-family timeout, task, wake timer or background loop.
    assert updated.count("tokio::time::timeout(") == raw.count("tokio::time::timeout(")
    assert updated.count("tokio::spawn(") == raw.count("tokio::spawn(")
    p.write_text(updated)
    print("OBHODUS_DNS_PARTIAL_FAMILY_SOURCE PASS")

if __name__ == "__main__":
    assert len(sys.argv) == 2 and not sys.flags.optimize
    apply(Path(sys.argv[1]).resolve())
