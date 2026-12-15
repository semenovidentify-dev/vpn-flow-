"""Measure the 332 quiet ACK cost on identical 331 host workloads. No Android changes."""
import csv
import hashlib
import os
from pathlib import Path
import statistics
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pixel330"))
import replay


def main(base, observed):
    with tempfile.TemporaryDirectory() as work:
        tmp = Path(work)
        bins = {}
        for tag, src in (("331", base), ("332", observed)):
            binary = tmp / ("host-" + tag)
            # Never share Cargo's path-package cache between source trees.
            with tempfile.TemporaryDirectory(dir=work) as target:
                replay.build(src, binary, Path(target))
            if b"idle331 interval_ms=" not in binary.read_bytes():
                raise RuntimeError("Wrong linked carrier meter: " + tag)
            print(tag, hashlib.sha256(binary.read_bytes()).hexdigest(), flush=True)
            bins[tag] = binary
        assert len({hashlib.sha256(b.read_bytes()).digest() for b in bins.values()}) == 2
        os.sched_setaffinity(0, {max(os.sched_getaffinity(0))})
        for b in bins.values():
            for mode in replay.MODES:
                replay.run(b, mode)
        out = tmp / "paired.csv"
        replay.measure(bins, out, 40)
        rows = list(csv.DictReader(out.read_text().splitlines()))
        if len(rows) != 240:
            raise RuntimeError("Incomplete paired measurements")
        for mode in replay.MODES:
            a, b = [[int(r["cpu_us"]) for r in rows if r["mode"] == mode and r["build"] == v] for v in bins]
            pct = [100 * (y/x-1) for x, y in zip(a, b)]
            print("ACTIVE_332", mode, "medians_us", statistics.median(a), statistics.median(b),
                  "median_paired_pct", round(statistics.median(pct), 3),
                  "slower_pairs", sum(v > 0 for v in pct), "of", len(pct))
        print(out.read_text(), end="")


if __name__ == "__main__":
    main(*(Path(v).resolve() for v in sys.argv[1:]))
