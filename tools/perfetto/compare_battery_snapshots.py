#!/usr/bin/env python3
"""Compare two existing adb shell dumpsys battery snapshots; no device writes."""
import argparse
import json
from pathlib import Path
import re


def counter_status(raw, percent):
    """Match Power331.fields. A plausible scale is not a calibrated counter."""
    if raw is None or raw <= 0:
        return "missing"
    if percent is None or not 2 <= percent <= 100:
        return "unverified"
    if not 200_000 * percent <= raw * 100 <= 30_000_000 * percent:
        return "suspect_scale"
    return "plausible"


def parse(raw):
    def number(key):
        hits = re.findall(r"^\s*" + re.escape(key) + r":\s*(-?\d+)\s*$", raw, re.M | re.I)
        return int(hits[0]) if len(hits) == 1 else None
    def power(key):
        hits = re.findall(r"^\s*" + re.escape(key) + r":\s*(true|false)\s*$", raw, re.M | re.I)
        return hits[0].lower() == "true" if len(hits) == 1 else None
    powers = [power(k) for k in ("AC powered", "USB powered", "Wireless powered", "Dock powered")]
    unplugged = False if any(v is True for v in powers) else (
        True if all(v is False for v in powers[:3]) else None)
    if number("status") in (2, 5):
        unplugged = False
    temp, level, charge = number("temperature"), number("level"), number("Charge counter")
    scale = number("scale")
    percent = level * 100 / scale if level is not None and scale and 0 <= level <= scale else None
    status = counter_status(charge, percent)
    return {"unplugged": unplugged,
            "temperature_c": temp / 10 if temp is not None and -400 <= temp <= 1000 else None,
            "level_percent": percent, "charge_status": status,
            "charge_raw": charge if charge is not None and charge > 0 else None,
            "charge_uah": charge if status == "plausible" else None}

def compare(before, after, minutes):
    if not 0 < minutes <= 1440:
        raise ValueError("elapsed minutes must be > 0 and <= 1440")
    def delta(key):
        a,b = before[key],after[key]
        return b-a if a is not None and b is not None else None
    charge = delta("charge_uah")
    valid = before["unplugged"] is True and after["unplugged"] is True
    # Positive charge delta is not a discharge measurement. Do not clamp it
    # to zero or pretend the fuel gauge has measured power.
    return {"minutes": minutes, "start": before, "end": after,
            "temperature_delta_c": delta("temperature_c"),
            "battery_percent_delta": delta("level_percent"),
            "discharge_uah_per_min": -charge/minutes if valid and charge is not None and charge < 0 else None,
            "notes": "Endpoint samples only; cannot establish peak temperature, continuous unplugged state, CPU or VPN-specific energy."}

def self_test():
    sample = """AC powered: false
USB powered: false
Wireless powered: false
Dock powered: false
status: 3
level: 20
scale: 100
temperature: 330
Charge counter: 1000000
"""
    a = parse(sample)
    b = parse(sample.replace("330", "350").replace("1000000", "970000"))
    out = compare(a,b,15)
    assert out["temperature_delta_c"] == 2 and out["discharge_uah_per_min"] == 2000
    assert compare(b,a,15)["discharge_uah_per_min"] is None
    assert compare(a,parse(sample.replace("USB powered: false","USB powered: true")),15)["discharge_uah_per_min"] is None
    assert compare(a,parse("temperature: 340"),15)["discharge_uah_per_min"] is None
    assert parse("temperature: 330\n temperature: 340")["temperature_c"] is None
    assert parse(sample.replace("1000000","-1"))["charge_uah"] is None
    bad = parse(sample.replace("1000000", "500"))
    assert bad["charge_raw"] == 500 and bad["charge_status"] == "suspect_scale"
    assert compare(a, bad, 5)["discharge_uah_per_min"] is None
    assert compare(a, a, 5)["discharge_uah_per_min"] is None
    print("OBHODUS_BATTERY_SNAPSHOT_FIXTURES PASS")

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--self-test", action="store_true")
    p.add_argument("before", nargs="?", type=Path)
    p.add_argument("after", nargs="?", type=Path)
    p.add_argument("--minutes", type=float)
    a = p.parse_args()
    if a.self_test:
        self_test()
    elif a.before and a.after and a.minutes is not None:
        print(json.dumps(compare(parse(a.before.read_text()),parse(a.after.read_text()),a.minutes),indent=2))
    else:
        p.error("provide both snapshots and actual elapsed --minutes")
