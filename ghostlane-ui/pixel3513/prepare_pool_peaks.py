#!/usr/bin/env python3
"""Avoid unnecessary atomic RMW on monotonic SOCKS buffer pool peaks."""
from pathlib import Path
import sys
p = Path(sys.argv[1]) / "olc/olc-client/src/copy.rs"
s = p.read_text()
edits = [
  [
    "static POOL: Pool = Pool::new();\n",
    "static POOL: Pool = Pool::new();\n\n/// These pool peaks never reset; avoid an atomic read-modify-write\n/// when the observed value cannot increase the high-water mark.\n/// A stale smaller load can only cause an unnecessary fetch_max.\nfn note_pool_peak(peak: &AtomicUsize, value: usize) {\n    if value > peak.load(Ordering::Relaxed) {\n        peak.fetch_max(value, Ordering::Relaxed);\n    }\n}\n"
  ],
  [
    "        self.peak.fetch_max(out, Ordering::Relaxed);",
    "        note_pool_peak(&self.peak, out);"
  ],
  [
    "        self.peak_bytes.fetch_max(bytes, Ordering::Relaxed);",
    "        note_pool_peak(&self.peak_bytes, bytes);"
  ],
  [
    "    #[tokio::test]\n    async fn a_local_close_half_closes_and_the_reply_still_flows() {",
    "    #[test]\n    fn pixel3513_pool_peaks_remain_exact_under_concurrent_updates() {\n        let peak = AtomicUsize::new(0);\n        std::thread::scope(|scope| {\n            for id in 0..4 {\n                let peak = &peak;\n                scope.spawn(move || {\n                    for i in 1..=4096 {\n                        note_pool_peak(peak, i * 4 + id);\n                        note_pool_peak(peak, 1);\n                    }\n                });\n            }\n        });\n        assert_eq!(peak.load(Ordering::Relaxed), 4096 * 4 + 3);\n        // Actual Pool accounting and retention use the same helper.\n        let pool = Pool::new();\n        let a = pool.take(COPY_BUFFER);\n        let b = pool.take(4096);\n        assert_eq!(pool.peak_lent(), 2);\n        assert_eq!(pool.peak_lent_bytes(), COPY_BUFFER + 4096);\n        pool.give(a);\n        pool.give(b);\n        for _ in 0..128 {\n            let buffer = pool.take(COPY_BUFFER);\n            pool.give(buffer);\n        }\n        assert_eq!(pool.lent(), 0);\n        assert_eq!(pool.lent_bytes(), 0);\n        assert_eq!(pool.peak_lent(), 2);\n        assert_eq!(pool.peak_lent_bytes(), COPY_BUFFER + 4096);\n        assert_eq!(pool.kept(), 1);\n        assert_eq!(pool.trim(), COPY_BUFFER);\n        assert_eq!(pool.kept(), 0);\n        assert_eq!(pool.peak_lent_bytes(), COPY_BUFFER + 4096);\n    }\n\n    #[tokio::test]\n    async fn a_local_close_half_closes_and_the_reply_still_flows() {"
  ]
]
for old, new in edits:
    if s.count(old) != 1:
        raise SystemExit("Unexpected pool peak anchor: " + old[:100])
    s = s.replace(old, new, 1)
p.write_text(s)
