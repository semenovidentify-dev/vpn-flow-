#!/usr/bin/env python3
"""Android-only lab policy: two shared Tokio workers, no other tuning."""
from pathlib import Path
import sys
p = Path(sys.argv[1]) / "crates/ghostlane-runtime/src/runtime.rs"
s = p.read_text()
def edit(old, new):
    global s
    if s.count(old) != 1:
        raise SystemExit(f"Unexpected runtime anchor: {old[:100]!r}")
    s = s.replace(old, new, 1)
edit("""    /// [`Profile::phone`] on iOS, [`Profile::host`] elsewhere.
    #[must_use]
    pub fn for_target() -> Self {
        if cfg!(target_os = "ios") {
            Self::phone()
        } else {
            Self::host()
        }
    }
""", """    /// Experimental Android profile: only worker count differs from host.
    #[must_use]
    pub fn android_lab() -> Self {
        Self { workers: 2, ..Self::host() }
    }

    /// iOS phone profile, isolated Android lab profile, or unchanged host.
    #[must_use]
    pub fn for_target() -> Self {
        if cfg!(target_os = "ios") {
            Self::phone()
        } else if cfg!(target_os = "android") {
            Self::android_lab()
        } else {
            Self::host()
        }
    }
""")
edit("""    /// xray-ffi's own plan idles a blocking thread 2 s on iOS, not Tokio's
""", """    #[test]
    fn pixel358_only_android_worker_count_changes() {
        let host = Profile::host();
        let lab = Profile::android_lab();
        assert_eq!(lab, Profile { workers: 2, ..host });
        assert_eq!(lab.max_blocking, MAX_BLOCKING);
        assert_eq!(lab.stack, WORKER_STACK);
        assert_eq!(lab.keep_alive, HOST_KEEP_ALIVE);
        let expected = if cfg!(target_os = "android") {
            lab
        } else if cfg!(target_os = "ios") {
            Profile::phone()
        } else {
            host
        };
        assert_eq!(Profile::for_target(), expected);
    }

    /// xray-ffi's own plan idles a blocking thread 2 s on iOS, not Tokio's
""")
p.write_text(s)
