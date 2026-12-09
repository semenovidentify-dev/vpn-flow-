#!/usr/bin/env python3
"""311 source-only: skip RTC timing instrumentation when RxStats is disabled."""
from pathlib import Path
import sys
p = Path(sys.argv[1]) / "olc/olc-rtc/src/peer.rs"
s = p.read_text()
for old, new in [
    ("    let mut turns = crate::rxstats::Turns::default();", "    let collect_turns = sh.rx_stats.is_some();\n    let mut turns = crate::rxstats::Turns::default();"),
    ("        let pumped = Instant::now();", "        let pumped = collect_turns.then(Instant::now);"),
    ("        turns.pump += pumped.elapsed();", "        if let Some(pumped) = pumped {\n            turns.pump += pumped.elapsed();\n        }"),
    ("                    let sank = Instant::now();", "                    let sank = collect_turns.then(Instant::now);"),
    ("                    turns.sink += sank.elapsed();", "                    if let Some(sank) = sank {\n                        turns.sink += sank.elapsed();\n                    }"),
    ("        turns.turn(now.saturating_duration_since(woke));\n        woke = now;", "        if collect_turns {\n            turns.turn(now.saturating_duration_since(woke));\n            woke = now;\n        }"),
    ("            woke = Instant::now();\n            continue;", "            if collect_turns {\n                woke = Instant::now();\n            }\n            continue;"),
    ("                Read::Datagram { .. } if !sh.ice_mode.udp() => woke = Instant::now(),", "                Read::Datagram { .. } if !sh.ice_mode.udp() => {\n                    if collect_turns { woke = Instant::now(); }\n                },"),
    ("                    woke = now;\n                    let fed = match relays.recv", "                    if collect_turns { woke = now; }\n                    let fed = match relays.recv"),
    ("                    turns.feed += now.elapsed();", "                    if collect_turns { turns.feed += now.elapsed(); }"),
    ("                woke = now;\n                let mut fed = Ok(false);", "                if collect_turns { woke = now; }\n                let mut fed = Ok(false);"),
    ("                woke = now;\n                let fed = conns.turn", "                if collect_turns { woke = now; }\n                let fed = conns.turn"),
    ("                woke = Instant::now();\n                let mut rtc = sh.rtc.lock()", "                if collect_turns { woke = Instant::now(); }\n                let mut rtc = sh.rtc.lock()"),
    ("            () = sh.kick.notified() => woke = Instant::now(),", "            () = sh.kick.notified() => {\n                if collect_turns { woke = Instant::now(); }\n            },"),
]:
    if s.count(old) != 1:
        raise SystemExit("Unexpected 3542 anchor: " + old[:80])
    s = s.replace(old, new, 1)
p.write_text(s)
