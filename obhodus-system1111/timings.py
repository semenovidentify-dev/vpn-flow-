#!/usr/bin/env python3
"""Aggregate numeric startup logs locally. No network, writes, IDs or raw output.

    adb logcat -d -v raw -s VPNFlowTiming:I '*:S' | python3 timings.py
    python3 timings.py --self-test

Keep the builds, transport choices and test conditions in separate captures.
Legacy 1.1.10 lacks a verified end marker, so legacy attempts never participate
in the latency percentiles for verified 1.1.11 starts. Stage durations overlap,
particularly when Auto verifies before HEV. Repeated stage values count per call.
"""
import collections
import json
import re
import sys

KEYS = set("""dispatch_ms options_ms profile_check_ms start_lock_ms network_select_ms
profile_read_ms previous_stop_ms core_load_ms rtc_prep_ms rules_ms dns_list_ms
event_ms guestlogin_ms kt_context_ms kt_session_ms kt_room_ms configuration_ms
conferences_ms join-token_ms leave_ms local_sdp_ms sdp_exchange_ms sfu_pin_ms
rtc_wait_ms peer_settle_ms hello_ms socks_bind_ms rtc_join_ms verify_ms
transport_ms tun_establish_ms hev_dispatch_ms attempt_ms dispatch_to_verified_ms""".split())
PROVIDER = {0: "other", 1: "mtslink", 2: "ktalk"}
PAIR = re.compile(r"([a-z0-9_-]{1,35})=([0-9]{1,7})")


def fields(line):
    if len(line) > 350:
        return {}
    tokens = line.rsplit("VPNFlowTiming:", 1)[-1].strip().split()
    if not 0 < len(tokens) <= 6:
        return {}
    row = {}
    for word in tokens:
        m = PAIR.fullmatch(word)
        if not m or m[1] in row or m[1] not in KEYS | {"rtc_provider"}:
            return {}
        value = int(m[2])
        if value > 600000 or (m[1] == "rtc_provider" and value not in PROVIDER):
            return {}
        row[m[1]] = value
    return row


def summary(lines):
    current = None
    routes = []
    accepted = 0
    verified = collections.Counter()
    all_values = collections.defaultdict(lambda: collections.defaultdict(list))
    attempts = []
    for line in lines:
        row = fields(line)
        if "attempt_ms" in row:
            attempts.append(row["attempt_ms"])
        if "dispatch_ms" in row:
            accepted += 1
            current = collections.defaultdict(list)
            routes = []
        if current is None:
            continue
        if "rtc_provider" in row:
            routes.append(PROVIDER[row["rtc_provider"]])
        for name, value in row.items():
            if name in KEYS:
                current[name].append(value)
        if "dispatch_to_verified_ms" in row:
            if (len(current["attempt_ms"]) == 1 and len(current["start_lock_ms"]) == 1
                    and current["dispatch_ms"][0] <= row["dispatch_to_verified_ms"]
                    and current["attempt_ms"][0] <= row["dispatch_to_verified_ms"]):
                route = ">".join(routes) if 0 < len(routes) <= 3 else "unclassified"
                verified[route] += 1
                for name, values in current.items():
                    all_values[route][name].extend(values)
            current = None

    def stats(items):
        data = sorted(items)
        n = len(data)
        return {"n": n, "p50_ms": data[(n-1)//2], "p95_ms": data[(95*n-1)//100]} if n else {}
    return {"dispatches": accepted, "verified": dict(verified),
            "unpaired_or_unverified": accepted - sum(verified.values()),
            "all_attempts_including_retries_and_failures": stats(attempts),
            "stages_for_verified_dispatches": {r: {k: stats(v) for k, v in data.items()}
                                                for r, data in all_values.items()}}


def self_test():
    assert not fields("untrusted=1")
    assert not fields("rtc_provider=1234")
    assert not fields("rtc_join_ms=5 unknown=33")
    sample = """dispatch_ms=3
start_lock_ms=22
attempt_ms=1000
dispatch_ms=7
options_ms=10
start_lock_ms=0
rtc_provider=1 rtc_prep_ms=12 rules_ms=2 dns_list_ms=0
rtc_join_ms=200
rtc_provider=2 rtc_prep_ms=9 rules_ms=0 dns_list_ms=1
rtc_join_ms=300
attempt_ms=600
dispatch_to_verified_ms=617
dispatch_ms=1
attempt_ms=1
dispatch_to_verified_ms=2
""".splitlines()
    out = summary(sample)
    assert out["verified"] == {"mtslink>ktalk": 1}
    assert out["unpaired_or_unverified"] == 2
    assert out["stages_for_verified_dispatches"]["mtslink>ktalk"]["rtc_join_ms"] == {"n": 2, "p50_ms": 200, "p95_ms": 300}
    assert summary(["attempt_ms=3"])["verified"] == {}
    print("TIMING_FILTER_PASS")


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-test"]:
        self_test()
    elif len(sys.argv) == 1:
        print(json.dumps(summary(sys.stdin), indent=2, sort_keys=True))
    else:
        raise SystemExit("Use stdin or --self-test.")
