"""Loss and delay tests for two expanded source trees. Never change the send window or enable queue trimming."""
import csv
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pixel330"))
import replay
import queue_probe


def run(base, candidate, out):
    out.mkdir(exist_ok=False)
    rows = []
    for version, src in ((331, base), (332, candidate)):
        with tempfile.TemporaryDirectory() as work:
            binary = out / f"host-{version}"
            replay.build(src, binary, Path(work), queue_probe.instrument)
        for delay in (0, 20, 50, 100):
            for link in ("clean", "loss"):
                values = replay.run(binary, f"{delay}_512_{link}_off")
                assert values["useful"] == 24 * 1024**2 and values["removed"] == 0
                row = dict(build=version, one_way_ms=delay, link=link, **values)
                print("LINK", row, flush=True)
                rows.append(row)
    with (out / "link.csv").open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    for left, right in zip(rows[:8], rows[8:], strict=True):
        for metric in left:
            if metric not in ("build", "cpu_us", "switches"):
                assert left[metric] == right[metric], (metric, left, right)
    print("332 eight delivery profiles PASS")


if __name__ == "__main__":
    if len(sys.argv) != 4 or sys.flags.optimize:
        raise SystemExit("use <331 core> <332 core> <new output directory>, assertions enabled")
    run(*(Path(path).resolve() for path in sys.argv[1:]))
