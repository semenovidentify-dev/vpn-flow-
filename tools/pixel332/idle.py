"""Re-run the same 331 synthetic peer against both actual writers in scratch copies."""
from pathlib import Path
import tempfile
import shutil
import subprocess
import sys
import os

HERE = Path(__file__).resolve().parent


def probe(root, updated):
    fixture = (HERE.parent / "pixel331/idle_probe.rs").read_text()
    if updated:
        # Keep the 331 inputs. First valid packet changes the window on both versions.
        for old, new in [
            ('assert!(number(idle, k) >= 6);',
             'assert_eq!(number(idle, k), if kind == "ack" { 1 } else { number(carrier, "kin") });'),
            ('assert_eq!(result.1 == 0, period < 5000);', 'assert!(result.1 > 0);'),
            ('assert!(frequent.2 > sparse.2 && sparse.2 > reference.2);',
             'assert!(frequent.2 < 420 && sparse.2 < 420);'),
        ]:
            assert fixture.count(old) == 1
            fixture = fixture.replace(old, new)
    with tempfile.TemporaryDirectory() as work:
        src = Path(work) / "core"
        shutil.copytree(root, src, ignore=shutil.ignore_patterns(".git", "target"))
        with (src / "olc/olc-vp8channel/src/transport.rs").open("a") as out:
            out.write(fixture)
        result = subprocess.run(["cargo", "+1.96.0", "test", "--locked", "-p", "olc-vp8channel",
                                 "--lib", "dwell_probe", "--", "--nocapture", "--test-threads=1"],
                                cwd=src, env=dict(os.environ, CARGO_TARGET_DIR=str(Path(work) / "target")),
                                stdout=subprocess.PIPE, text=True)
        print(result.stdout, flush=True)
        result.check_returncode()
    rows = {}
    for line in result.stdout.splitlines():
        if "DWELL kind=" in line and " carrier " in line:
            data = dict(field.split("=") for field in line.split("DWELL ")[1].split() if "=" in field)
            key = data.pop("kind"), int(data.pop("period"))
            rows[key] = {k: int(v) for k, v in data.items()}
    assert len(rows) == 8
    return rows


def compare(first, second):
    for key, a in first.items():
        b = second[key]
        if key[0] not in ("ack", "repeat"):
            assert a == b
            continue
        for row in (a, b):
            assert row["kin"] == (20 if key[1] == 3000 else 7)
            assert row["kout"] == row["repeat"] == (row["kin"] if key[0] == "repeat" else 0)
            assert row["retrans"] == row["refused"] == row["drop"] == 0
            assert row["forced"] == 30
        for field in ("tx", "tx_bytes", "ticks"):
            ratio = b[field] * a["interval_ms"] / (a[field] * b["interval_ms"])
            print("RATE_332", *key, field, a[field], b[field], round(100 * (ratio - 1), 2))
            assert ratio < 0.9


if __name__ == "__main__":
    if sys.flags.optimize or len(sys.argv) != 3:
        raise SystemExit("Require two effective native trees, assertions on")
    compare(probe(Path(sys.argv[1]), False), probe(Path(sys.argv[2]), True))
