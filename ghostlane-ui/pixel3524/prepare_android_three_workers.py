#!/usr/bin/env python3
"""Staged 307: test three Android Tokio workers, preserve remaining profile."""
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
apply("crates/ghostlane-runtime/src/runtime.rs", [("Self { workers: 2, ..Self::host() }", "Self { workers: 3, ..Self::host() }"),
    ("assert_eq!(lab, Profile { workers: 2, ..host });", "assert_eq!(lab, Profile { workers: 3, ..host });")])
apply("crates/ghostlane-runtime/tests/pixel358_runtime.rs", [("let profile = if workers == 2 { Profile::android_lab() } else { Profile { workers, ..Profile::host() } };", "let profile = Profile { workers, ..Profile::host() };")])
