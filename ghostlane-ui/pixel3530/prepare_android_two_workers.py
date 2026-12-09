#!/usr/bin/env python3
"""308 energy-priority candidate: two Android workers on the full 307 stack."""
from pathlib import Path
import sys
p = Path(sys.argv[1]) / "crates/ghostlane-runtime/src/runtime.rs"
s = p.read_text()
for old, new in [
    ("Self { workers: 3, ..Self::host() }", "Self { workers: 2, ..Self::host() }"),
    ("assert_eq!(lab, Profile { workers: 3, ..host });", "assert_eq!(lab, Profile { workers: 2, ..host });"),
]:
    if s.count(old) != 1:
        raise SystemExit("Unexpected 3530 anchor: " + old)
    s = s.replace(old, new, 1)
p.write_text(s)
