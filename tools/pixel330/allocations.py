#!/usr/bin/env python3
"""Measure Linux fixture allocator requests separately from the CPU comparisons."""
import argparse
import json
import os
from pathlib import Path
import statistics
import subprocess
import replay


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="Local output directory from replay.py")
    parser.add_argument("builds", nargs="+", type=int)
    args = parser.parse_args()
    for mode in replay.MODES:
        for version in args.builds:
            binary = (args.out / f"host-{version}").resolve()
            requests = []
            for _ in range(5):
                env = dict(os.environ, OBHODUS_WORKLOAD=mode,
                           LD_PRELOAD="libjemalloc.so.2", MALLOC_CONF="stats_print:true,stats_print_opts:J")
                p = subprocess.run([str(binary), "--exact", replay.TEST, "--nocapture", "--test-threads=1"],
                                   env=env, text=True, timeout=90, capture_output=True, check=True)
                if "1 passed" not in p.stdout or "ENERGY_REPLAY " not in p.stdout:
                    raise RuntimeError("Missing test")
                data = json.loads(p.stderr)["jemalloc"]
                arena = data["stats.arenas"]["merged"]
                requests.append(sum(arena[size]["nrequests"] for size in ("small", "large")))
            print(mode, version, "jemalloc", data["version"].split("-")[0],
                  "requests_median", statistics.median(requests),
                  "range", min(requests), max(requests), flush=True)


if __name__ == "__main__":
    main()
