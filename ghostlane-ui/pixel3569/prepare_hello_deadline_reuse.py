#!/usr/bin/env python3
"""313 after 3566: reuse the same absolute deadline timer throughout the hello race."""
from pathlib import Path
import sys
p = Path(sys.argv[1]) / "olc/olc-client/src/hello.rs"
s = p.read_text()
for old, new in [
    ("        let deadline = self.deadline;\n        let mut opening:", "        let deadline = self.deadline;\n        let mut deadline_timer = std::pin::pin!(tokio::time::sleep_until(deadline));\n        let mut opening:"),
    ("                () = tokio::time::sleep_until(deadline) => return Err(HelloError::Timeout),", "                () = &mut deadline_timer => return Err(HelloError::Timeout),"),
]:
    assert s.count(old) == 1, old
    s = s.replace(old, new, 1)
p.write_text(s)
print("VPNFLOW_PIXEL3569_SOURCE PASS")
