#!/usr/bin/env python3
"""Compare matched workload repetitions. Intervals describe one runner only."""
import argparse
import csv
from pathlib import Path
import random
from statistics import median


def summarize(rows, before="329", after="330"):
    def delta(pairs):
        return 100 * (median(y for _, y in pairs) / median(x for x, _ in pairs) - 1)
    results = {}
    for mode in sorted({r["mode"] for r in rows}):
        matched = {}
        for r in rows:
            if r["mode"] != mode or r["build"] not in (before, after):
                continue
            trial = matched.setdefault(int(r["trial"]), {})
            if r["build"] in trial:
                raise ValueError("Duplicate observation")
            trial[r["build"]] = r
        pairs = []
        for trial in matched.values():
            a, b = trial[before], trial[after]
            if any(a[k] != b[k] for k in a if k not in ("build", "cpu_us", "switches")):
                raise ValueError("Workload mismatch")
            pairs.append((int(a["cpu_us"]), int(b["cpu_us"])))
        rand = random.Random(330)
        estimates = sorted(delta(rand.choices(pairs, k=len(pairs))) for _ in range(10_000))
        results[mode] = (len(pairs), median(a for a, _ in pairs), median(b for _, b in pairs),
                         round(delta(pairs), 3), round(estimates[249], 3), round(estimates[9749], 3))
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="+", type=Path)
    args = parser.parse_args()
    print("file mode n cpu_us_329 cpu_us_330 delta_pct p2.5 p97.5")
    for path in args.input:
        with path.open(newline="") as f:
            for name, result in summarize(list(csv.DictReader(f))).items():
                print(path.name, name, *result)
