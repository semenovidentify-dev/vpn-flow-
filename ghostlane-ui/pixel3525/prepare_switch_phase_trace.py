#!/usr/bin/env python3
"""Staged 307: thresholded phase timing for new SOCKS and DNS requests."""
from pathlib import Path
import sys
root = Path(sys.argv[1])
def apply(path, pairs):
    p = root / path
    s = p.read_text()
    for old, new in pairs:
        if s.count(old) != 1:
            raise SystemExit(f"Unexpected 307 anchor in {path}: {old[:90]!r}")
        s = s.replace(old, new, 1)
    p.write_text(s)
apply("olc/olc-client/src/socks.rs", [("        let (session, _) = match self.wait_session().await {", "        let started = std::time::Instant::now();\n        let session_result = self.wait_session().await;\n        let elapsed = started.elapsed();\n        if elapsed >= std::time::Duration::from_millis(500) {\n            crate::debug!(\"pixel307 slow phase=session_wait ms={}\", elapsed.as_millis());\n        }\n        let (session, _) = match session_result {"),
    ("        let mut stream = match session.open_stream().await {", "        let started = std::time::Instant::now();\n        let stream_result = session.open_stream().await;\n        let elapsed = started.elapsed();\n        if elapsed >= std::time::Duration::from_millis(500) {\n            crate::debug!(\"pixel307 slow phase=stream_open ms={}\", elapsed.as_millis());\n        }\n        let mut stream = match stream_result {"),
    ("        match send_connect(&mut stream, host, port).await {", "        let started = std::time::Instant::now();\n        let result = send_connect(&mut stream, host, port).await;\n        let elapsed = started.elapsed();\n        if elapsed >= std::time::Duration::from_millis(500) {\n            crate::debug!(\"pixel307 slow phase=exit_connect ms={}\", elapsed.as_millis());\n        }\n        match result {")])
apply("olc/olc-client/src/dns.rs", [("                _ = tokio::time::timeout(QUERY_DEADLINE, query_over_stream(&session, &host, &query, &reply)) => {}", "                result = tokio::time::timeout(QUERY_DEADLINE, query_over_stream(&session, &host, &query, &reply)) => {\n                    if result.is_err() {\n                        crate::debug!(\"pixel307 dns deadline elapsed\");\n                    }\n                }"),
    ("    let mut stream: Stream = match session.open_stream().await {", "    let started = std::time::Instant::now();\n    let opened = session.open_stream().await;\n    let elapsed = started.elapsed();\n    if elapsed >= std::time::Duration::from_millis(500) {\n        crate::debug!(\"pixel307 slow phase=dns_stream_open ms={}\", elapsed.as_millis());\n    }\n    let mut stream: Stream = match opened {"),
    ("    match exchange_tcp(&mut stream, query).await {", "    let started = std::time::Instant::now();\n    let answer = exchange_tcp(&mut stream, query).await;\n    let elapsed = started.elapsed();\n    if elapsed >= std::time::Duration::from_millis(500) {\n        crate::debug!(\"pixel307 slow phase=dns_exchange ms={}\", elapsed.as_millis());\n    }\n    match answer {")])
