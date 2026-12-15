"""Summarise one numbered Android journal. No raw lines, endpoints, hashes or room data in output."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pixel330"))
import energy

STAMP = re.compile(r"rtc: (\d{4}/\d\d/\d\d \d\d:\d\d:\d\d) (.+)")
LOSS = re.compile(r"Network lost(?: selected=(true|false) t_ms=(\d{1,15}))?")


def analyze(lines):
    expected = last = start = active = None
    gaps, partial, errors, incidents = 0, 0, 0, []
    groups = [[]]
    for line in lines:
        line = line.strip()
        if line == "--- tunnel diagnostics ---":
            break
        if header := re.fullmatch(r"Entries: (\d{1,8})", line):
            if expected is not None or last is not None:
                raise ValueError("multiple exports")
            expected = int(header[1])
            continue
        row = re.fullmatch(r"(\d{1,8})\. (.+)", line)
        if not row:
            continue
        n, msg = int(row[1]), row[2]
        if last is not None and n <= last:
            raise ValueError("duplicate or unordered records")
        if n != (last or 0) + 1:
            gaps += 1
            groups.append([])
            active = start = None
        last = n
        stamp = STAMP.fullmatch(msg)
        if not stamp and re.match(r"rtc: \d{4}/", msg):
            partial += 1
            continue
        groups[-1].append(line)
        if stamp:
            when = datetime.strptime(stamp[1], "%Y/%m/%d %H:%M:%S")
            body = stamp[2]
            if body == "[pc] INFO: ICE connection state changed: failed":
                active = dict(entry=n, ice_failed=when.isoformat(), losses=[], no_upstream=0,
                              retry_seconds=[], next_session_seconds=None, vpn_reconnected=False)
                incidents.append(active)
                start = when
            elif body.startswith("direct ") and " failed:" in body:
                errors += 1
            elif active and re.fullmatch(r"session \S+ opened \(device=.*\)", body):
                delta = int((when - start).total_seconds())
                if active["next_session_seconds"] is None and delta >= 0:
                    active["next_session_seconds"] = delta
        if not active:
            continue
        if loss := LOSS.fullmatch(msg):
            active["losses"].append(dict(entry=n, selected=loss[1] == "true" if loss[1] else None))
        elif msg.startswith("No upstream network"):
            active["no_upstream"] += 1
        elif retry := re.fullmatch(r"Retrying transport after no upstream network in (\d{1,4})s", msg):
            active["retry_seconds"].append(int(retry[1]))
        elif msg.startswith("VPN transport reconnected"):
            active["vpn_reconnected"] = True
            active = start = None
        elif msg.startswith(("VPN tunnel established", "VPN disconnected", "VPN stopped")):
            active = start = None
    if last is None:
        raise ValueError("numbered export required")
    return dict(declared=expected, last_number=last, gap_count=gaps, partial_rtc=partial,
                numbering_matches=expected == last and gaps == 0 and not partial,
                direct_errors=errors, ice_failures=incidents,
                counter_groups=[energy.parse_journal(g) for g in groups if g])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("journal", type=Path)
    try:
        with cli.parse_args().journal.open(encoding="utf-8-sig", errors="replace") as stream:
            report = analyze(stream)
        print(json.dumps(report, indent=2))
    except (ValueError, OSError, IndexError):
        cli.error("Use a single numbered journal in its original order.")
