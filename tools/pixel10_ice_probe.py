#!/usr/bin/env python3
"""Read only existing ICE path logs; never print raw logs, addresses or credentials.

The result is evidence of paths reported by the pinned RTC implementation,
not proof of a currently connected session. A relay does not identify its
underlying UDP/TCP transport. Missing evidence is reported as unknown.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import subprocess

from pixel10_profile import TARGETS

PATH = re.compile(r"\bwebrtc: ([^\r\n]+?) ICE nominated pair: (direct udp|tcp|relay)( \(moved\))?\s*$")

def summarize(lines):
    paths = Counter()
    latest = {}
    moves = 0
    for line in lines:
        match = PATH.search(line)
        if not match:
            continue
        peer, path, moved = match.groups()
        paths[path] += 1
        latest[peer] = path
        moves += bool(moved)
    return {
        "reported_path_events": dict(sorted(paths.items())),
        "last_reported_paths_by_peer_count": dict(sorted(Counter(latest.values()).items())),
        "reported_moves": moves,
        "status": "observed" if paths else "unknown",
        "scope": "historical log evidence, not live session verification",
    }

def adb(*args):
    return subprocess.run(["adb", *args], check=True, capture_output=True,
                          text=True, timeout=30).stdout

def self_test():
    sample = [
        "12-08 03:10:00 I tag: webrtc: publisher ICE nominated pair: tcp",
        "12-08 03:10:01 I tag: webrtc: subscriber ICE nominated pair: direct udp",
        "12-08 03:11:00 I tag: webrtc: subscriber ICE nominated pair: relay (moved)",
        "webrtc: peer ICE nominated pair: tcp unauthorized trailing data",
        "auth: secret-example",
    ]
    got = summarize(sample)
    assert got["reported_path_events"] == {"direct udp": 1, "relay": 1, "tcp": 1}
    assert got["last_reported_paths_by_peer_count"] == {"relay": 1, "tcp": 1}
    assert got["reported_moves"] == 1
    assert summarize(["no evidence"])["status"] == "unknown"
    assert "secret-example" not in json.dumps(got)
    assert "publisher" not in json.dumps(got)
    assert "subscriber" not in json.dumps(got)
    print("ICE log parser self-test passed")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--target", choices=TARGETS)
    source.add_argument("--log-file", type=Path)
    source.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return
    if args.log_file:
        with args.log_file.open(encoding="utf-8", errors="replace") as stream:
            result = summarize(stream)
        result["source"] = "local log file"
    else:
        pids = adb("shell", "pidof", TARGETS[args.target]).split()
        if len(pids) != 1 or not pids[0].isdigit():
            parser.error("Expected one running main app process; no verified PID")
        pid = pids[0]
        # No global logcat dump, no clearing counters, no packet capture.
        logs = adb("logcat", "-d", "--pid=" + pid, "-t", "2000")
        if adb("shell", "pidof", TARGETS[args.target]).split() != [pid]:
            parser.error("App process changed during capture; retry")
        result = summarize(logs.splitlines())
        result["source"] = "bounded logcat snapshot"
        result["target"] = args.target
    print(json.dumps(result, indent=2))

if __name__ == "__main__":
    main()
