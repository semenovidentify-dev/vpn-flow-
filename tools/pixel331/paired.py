"""Reanalyse archived paired transfers only. Never install a queue filter."""
import csv
import json
from pathlib import Path
from statistics import median

SOURCE = Path(__file__).resolve().parents[1] / "pixel330/results/queue_pairs.csv"
METRICS = ("virtual_us", "carrier_bytes", "remote_rto", "local_repeat", "max_q", "max_age_us", "cpu_us")


def summarize(rows):
    indexed = {}
    for r in rows:
        key = int(r["run"]), int(r["delay"]), r["loss"], r["trim"]
        if key in indexed or int(r["useful"]) != 24 * 1024**2:
            raise ValueError("duplicate or partial transfer")
        if key[-1] == "off" and int(r["removed"]):
            raise ValueError("invalid reference")
        indexed[key] = r
    profiles = [(d, loss) for d in (0, 20, 50, 100) for loss in ("clean", "loss")]
    if set(indexed) != {(i, d, loss, side) for i in range(7) for d, loss in profiles
                        for side in ("off", "on")}:
        raise ValueError("incomplete pairing")
    result = []
    for d, loss in profiles:
        case = dict(added_rtt_ms=d*2, profile=loss, pairs=7)
        for k in METRICS:
            pairs = [(int(indexed[i, d, loss, "off"][k]), int(indexed[i, d, loss, "on"][k]))
                     for i in range(7)]
            if any(a <= 0 or b < 0 for a, b in pairs):
                raise ValueError("invalid measurement")
            diff = [100 * (b/a-1) for a, b in pairs]
            case[k] = dict(off=median(a for a, _ in pairs), on=median(b for _, b in pairs),
                           increases=sum(b > a for a, b in pairs), median_delta_pct=round(median(diff), 3),
                           worst_delta_pct=round(max(diff), 3))
        result.append(case)
    return result


if __name__ == "__main__":
    with SOURCE.open(newline="") as stream:
        print(json.dumps(summarize(csv.DictReader(stream)), indent=2))
