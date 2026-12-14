#!/usr/bin/env python3
"""Read one Obhodus journal locally or take two read-only Android battery snapshots."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "perfetto"))
import compare_battery_snapshots as battery

GATES = "off peer health stale data ctrl writer wait".split()
RESETS = "rstate rlink rkey rtx rtc_tx rdg_tx rtc_rx rgap rdata rdg_rx rtimer rgate".split()
OTHER = "bad foreign echo dst ctl pre epoch dg_bad".split()
DETAILS = "queued flight wack ack rep mix".split()
IDLE = "interval_ms ticks relaxed other".split() + GATES + RESETS + DETAILS + OTHER
EXT = "charge_raw charge_status temp_deci_c".split()

TUN = "tx_packets rx_packets tx_bytes rx_bytes".split()
CARRIER = ("ticks relaxed capped skipped tx tx_bytes empty forced refused rx peer_idle "
           "control other kout kin retrans repeat drop").split()
BATTERY = "age_ms battery_pct charge_uah charging_at_sample".split()
WINDOW = BATTERY + TUN + "interval_ms interactive wake_lock".split()
BOOL = {"interactive", "wake_lock", "charging_at_sample"}


def fields(body, keys):
    values = {}
    for pair in body.split():
        key, _, val = pair.partition("=")
        if key not in keys or key in values:
            return None
        if key in BOOL and val in ("true", "false"):
            values[key] = val == "true"
        elif key == "charge_status":
            if val not in ("missing", "unverified", "suspect_scale", "plausible"):
                return None
            values[key] = val
        elif key in BATTERY[1:] + ["charge_raw", "temp_deci_c"] and val == "unknown":
            values[key] = None
        elif key == "temp_deci_c":
            if not re.fullmatch(r"-?[0-9]{1,4}", val) or not -400 <= int(val) <= 1000:
                return None
            values[key] = int(val)
        elif key not in BOOL and re.fullmatch(r"[0-9]{1,19}", val):
            values[key] = int(val)
        else:
            return None
    if len(values) != len(keys) or values.get("interval_ms", 1) <= 0:
        return None
    if (values.get("battery_pct") or 0) > 100:
        return None
    return values


def power_fields(body, keys):
    # All three extension fields must arrive together. Re-evaluate the scale
    # even for 330 journals and verify rather than trust a 331 status label.
    extended = any(k + "=" in body for k in EXT)
    row = fields(body, keys + EXT if extended else keys)
    if row is None:
        return None
    raw = row.get("charge_raw", row["charge_uah"])
    status = battery.counter_status(raw, row["battery_pct"])
    approved = raw if status == "plausible" else None
    if extended and (row["charge_status"] != status or row["charge_uah"] != approved):
        return None
    row.update(charge_status=status, charge_uah=approved, charge_raw=raw)
    return row


def valid_idle(r):
    # Gate totals are disjoint. Queue snapshots and parsed command classes
    # are details of those counts, never additional ticks or resets.
    return (r["ticks"] == r["relaxed"] + sum(r[k] for k in GATES)
            and r["other"] == sum(r[k] for k in OTHER)
            and r["ack"] + r["rep"] + r["mix"] <= r["rdata"]
            and max(r["queued"], r["flight"]) <= r["data"]
            and r["wack"] <= r["writer"]
            and r["rgate"] <= r["ticks"] - r["relaxed"] - r["wait"])


def idle_summary(rows):
    if not rows:
        return None
    def totals(keys):
        return {key: sum(row[key] for row in rows) for key in keys}
    return dict(windows=len(rows), seconds=sum(r["interval_ms"] for r in rows) / 1000,
                totals=totals(["ticks", "relaxed", "other"]),
                first_blocker_ticks=totals(GATES), dwell_interruptions=totals(RESETS),
                other_frames=totals(OTHER), subsets=totals(DETAILS))


def segment(rows):
    initial, final = rows[0], rows[-1]
    elapsed = final["age_ms"] - initial["age_ms"]
    problems = []
    if not elapsed:
        problems.append("missing_interval")
    if any(r["charging_at_sample"] is not False for r in rows):
        problems.append("charging_or_unknown")
    charges = [r["charge_uah"] for r in rows]
    if not all(charges):
        problems.extend(sorted({"charge_" + r["charge_status"] for r in rows
                                if r["charge_status"] != "plausible"}))
    elif any(b > a for a, b in zip(charges, charges[1:])):
        problems.append("charge_increased")
    elif charges[0] == charges[-1]:
        problems.append("no_gauge_change")
    temperatures = [None if r.get("temp_deci_c") is None else r["temp_deci_c"]/10 for r in rows]
    delta = (None if None in (temperatures[0], temperatures[-1]) or not elapsed
             else round(temperatures[-1]-temperatures[0], 1))
    pct = [r["battery_pct"] for r in (initial, final)]
    return dict(start_age_ms=initial["age_ms"], end_age_ms=final["age_ms"],
                windows=len(rows)-1, minutes=round(elapsed / 60000, 3),
                screen_on_endpoints=sum(r["interactive"] for r in rows[1:]),
                lock_held_endpoints=sum(r["wake_lock"] for r in rows[1:]),
                tun={k: sum(r[k] for r in rows[1:]) for k in TUN},
                device_percent_points_lost=None if None in pct else pct[0]-pct[1],
                device_uah_lost=None if problems else charges[0]-charges[-1],
                device_mah_per_hour=None if problems else round((charges[0]-charges[-1])*3600/elapsed, 3),
                battery_temp_delta_c=delta,
                battery_samples=[dict(age_ms=r["age_ms"], temp_c=t, percent=r["battery_pct"],
                                      charge_raw=r["charge_raw"], status=r["charge_status"])
                                 for r, t in zip(rows, temperatures)],
                flags=problems)


def parse_journal(lines):
    # A reset, missing interval or new connection never bridges two charge samples.
    groups, carrier, idle, resets, gaps, rejected = [], [], [], 0, 0, 0
    for line in lines:
        if line.strip() == "--- tunnel diagnostics ---":
            break
        match = re.search(r"\b(power: (?:baseline |counters_reset )?|carrier |idle331 )(?=(?:interval_ms|age_ms)=)", line)
        if not match:
            continue
        label = match.group(1)
        body = line[match.end():]
        if label == "idle331 ":
            row = fields(body, IDLE)
            if row and valid_idle(row):
                idle.append(row)
            else:
                rejected += 1
            continue
        is_carrier = label == "carrier "
        row = (fields(body, ["interval_ms"] + CARRIER) if is_carrier else
               power_fields(body, WINDOW if label == "power: " else BATTERY))
        if not row:
            rejected += 1
            if not is_carrier and groups and groups[-1]:
                groups.append([])
            continue
        if is_carrier:
            carrier.append(row)
        elif label != "power: ":
            resets += int("counters_reset" in label)
            groups.append([row])
        elif not groups or not groups[-1] or row["age_ms"] - groups[-1][-1]["age_ms"] != row["interval_ms"]:
            gaps += 1
            groups.append([row])
        else:
            groups[-1].append(row)
    result = dict(segments=[segment(g) for g in groups if g], resets=resets, gaps=gaps,
                  rejected_lines=rejected, carrier_all_complete_windows=None,
                  idle_all_complete_windows=idle_summary(idle),
                  note="Whole-device endpoints only. Carrier windows use a separate clock and may span sessions.")
    if carrier:
        secs = sum(r["interval_ms"] for r in carrier) / 1000
        totals = {k: sum(r[k] for r in carrier) for k in CARRIER}
        result["carrier_all_complete_windows"] = dict(
            windows=len(carrier), seconds=secs, totals=totals,
            rates_per_second={k: round(totals[k]/secs, 3) for k in ("ticks", "tx", "tx_bytes", "rx", "peer_idle", "other", "repeat", "retrans")},
            zero_kcp_windows=sum(r["kin"] == r["kout"] == 0 for r in carrier))
    return result


def battery_pair(minutes):
    # Keep one host timer, no polling on the device. Never save identifiers.
    def snapshot():
        raw = subprocess.check_output(
            ["adb", "shell", "cat /proc/sys/kernel/random/boot_id && cat /proc/uptime && dumpsys battery"],
            text=True, timeout=20, stderr=subprocess.DEVNULL)
        boot, uptime, body = raw.split("\n", 2)
        parsed = battery.parse(body)
        if (not re.fullmatch(r"[a-fA-F0-9-]{36}", boot.strip()) or
                "updates stopped" in body.lower() or parsed["unplugged"] is not True):
            raise ValueError("Invalid snapshot")
        return boot.strip(), float(uptime.split()[0]), parsed

    a, start, before = snapshot()
    print("First snapshot ready. No polling until the end.", file=sys.stderr)
    time.sleep(60*minutes)
    b, end, after = snapshot()
    if a != b or abs(end - start - 60*minutes) > max(10, minutes * 1.2):
        raise ValueError("Reboot or incomplete measurement")
    result = battery.compare(before, after, (end - start)/60)
    if result["discharge_uah_per_min"] == 0:
        result["discharge_uah_per_min"] = None
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--journal", type=Path, help="Local exported text file")
    source.add_argument("--adb-minutes", type=int, choices=range(1, 181), metavar="N",
                        help="1–180 min, existing wireless ADB connection, unplugged")
    args = parser.parse_args()
    try:
        if args.journal:
            with args.journal.open(encoding="utf-8-sig", errors="replace") as stream:
                report = parse_journal(stream)
            if not (report["segments"] or report["carrier_all_complete_windows"] or report["idle_all_complete_windows"]):
                parser.error("No complete power, idle or carrier records found")
        else:
            report = battery_pair(args.adb_minutes)
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        parser.error("Read failed. Check the file or a single unplugged device on wireless ADB with a valid battery state.")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
