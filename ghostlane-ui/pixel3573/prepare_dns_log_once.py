#!/usr/bin/env python3
"""313 post-3563: avoid repeated atomic writes for once-per-client DNS diagnostic."""
from pathlib import Path
import sys
p = Path(sys.argv[1]) / "olc/olc-client/src/dns.rs"
s = p.read_text()
for old, new in [
    ("        if !self.dns_direct_announced.swap(true, Ordering::Relaxed) {", "        if first_direct_announcement(&self.dns_direct_announced) {"),
    ("impl Inner {\n    fn take_dns_slot", "// The flag is initialized once per Inner and never reset. Most direct DNS\n// queries should only load it, rather than take ownership of its cache line.\n// compare_exchange preserves exactly one successful first announcement\n// even if several Tokio workers see false at the same time.\nfn first_direct_announcement(flag: &std::sync::atomic::AtomicBool) -> bool {\n    !flag.load(Ordering::Relaxed)\n        && flag.compare_exchange(false, true, Ordering::Relaxed, Ordering::Relaxed).is_ok()\n}\n\nimpl Inner {\n    fn take_dns_slot"),
    ("    #[test]\n    fn a_question_names_its_name() {", "    #[test]\n    fn pixel3573_direct_dns_announcement_is_once_under_contention() {\n        use std::sync::{Barrier, atomic::{AtomicBool, AtomicUsize, Ordering}};\n        let announced = AtomicBool::new(false);\n        let winners = AtomicUsize::new(0);\n        let barrier = Barrier::new(8);\n        std::thread::scope(|scope| {\n            for _ in 0..8 {\n                scope.spawn(|| {\n                    barrier.wait();\n                    for _ in 0..1024 {\n                        if first_direct_announcement(&announced) {\n                            winners.fetch_add(1, Ordering::Relaxed);\n                        }\n                    }\n                });\n            }\n        });\n        assert_eq!(winners.load(Ordering::Relaxed), 1);\n        assert!(announced.load(Ordering::Relaxed));\n        assert!(!first_direct_announcement(&announced));\n    }\n\n    #[test]\n    fn a_question_names_its_name() {"),
]:
    assert s.count(old) == 1, old[:100]
    s = s.replace(old, new, 1)
p.write_text(s)
print("VPNFLOW_PIXEL3573_SOURCE PASS")
