#!/usr/bin/env python3
"""311 source-only: wipe temporary SOCKS login buffers on scope exit."""
from pathlib import Path
import sys
p = Path(sys.argv[1]) / "olc/olc-client/src/socks.rs"
s = p.read_text()
for old, new in [
    ("    let mut got_user = [0u8; 255];", "    // Wipe credentials even on a failed or cancelled async handshake.\n    let mut got_user = zeroize::Zeroizing::new([0u8; 255]);"),
    ("    let mut got_pass = [0u8; 255];", "    let mut got_pass = zeroize::Zeroizing::new([0u8; 255]);"),
]:
    if s.count(old) != 1:
        raise SystemExit("Unexpected SOCKS credential anchor")
    s = s.replace(old, new, 1)
p.write_text(s)
