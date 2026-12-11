#!/usr/bin/env python3
"""326 isolated RTC diagnostic clock candidate; no transport policy changes."""
import subprocess
import sys
from pathlib import Path
import json
PIN = "b51b37cbe3cb19332cae0e3a7e1c57b81fa19546"
TARGET = "olc/olc-rtc/src/peer.rs"
EDITS = json.loads("[[\"    let mut turns = crate::rxstats::Turns::default();\\n    let mut woke = Instant::now();\",\"    let diagnostic = sh.rx_stats.is_some();\\n    let mut turns = crate::rxstats::Turns::default();\\n    let mut woke = diagnostic_stamp(diagnostic, Instant::now);\",1],[\"        let pumped = Instant::now();\",\"        let pumped = diagnostic_stamp(diagnostic, Instant::now);\",1],[\"        turns.pump += pumped.elapsed();\",\"        if let Some(pumped) = pumped {\\n            turns.pump += pumped.elapsed();\\n        }\",1],[\"                    let sank = Instant::now();\",\"                    let sank = diagnostic_stamp(diagnostic, Instant::now);\",1],[\"                    turns.sink += sank.elapsed();\",\"                    if let Some(sank) = sank {\\n                        turns.sink += sank.elapsed();\\n                    }\",1],[\"        turns.turn(now.saturating_duration_since(woke));\\n        woke = now;\",\"        if let Some(previous) = woke {\\n            turns.turn(now.saturating_duration_since(previous));\\n            woke = Some(now);\\n        }\",1],[\"woke = Instant::now()\",\"woke = diagnostic_stamp(diagnostic, Instant::now)\",4],[\"woke = now;\",\"woke = diagnostic.then_some(now);\",3],[\"                    turns.feed += now.elapsed();\",\"                    if diagnostic {\\n                        turns.feed += now.elapsed();\\n                    }\",1],[\"async fn drive(sh: Arc<Shared>, sock: UdpSocket, tx: mpsc::Sender<PeerEvent>) {\",\"// Diagnostic-only clock reads must not run on the normal receive path.\\nfn diagnostic_stamp(enabled: bool, clock: impl FnOnce() -> Instant) -> Option<Instant> {\\n    enabled.then(clock)\\n}\\n\\nasync fn drive(sh: Arc<Shared>, sock: UdpSocket, tx: mpsc::Sender<PeerEvent>) {\",1],[\"    /// With the switch unset (the default), a peer keeps no receive\",\"    #[test]\\n    fn pixel3620_disabled_diagnostics_do_not_read_clock() {\\n        let at = Instant::now();\\n        let mut reads = 0;\\n        for _ in 0..4096 {\\n            assert_eq!(diagnostic_stamp(false, || { reads += 1; at }), None);\\n        }\\n        assert_eq!(reads, 0);\\n        assert_eq!(diagnostic_stamp(true, || { reads += 1; at }), Some(at));\\n        assert_eq!(reads, 1);\\n    }\\n\\n    /// With the switch unset (the default), a peer keeps no receive\",1]]")
def patch(source):
    for old, new, count in EDITS:
        if source.count(old) != count:
            raise SystemExit("Unexpected RTC clock anchor: " + repr(old[:100]))
        source = source.replace(old, new)
    return source

def main():
    if len(sys.argv) != 2 or sys.flags.optimize:
        raise SystemExit("expected exact disposable core tree, assertions enabled")
    root = Path(sys.argv[1]).resolve()
    assert subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip() == PIN
    p = root / TARGET
    p.write_text(patch(p.read_text()))
    print("OBHODUS_326_RTC_CLOCK_SOURCE PASS")

if __name__ == "__main__":
    main()
