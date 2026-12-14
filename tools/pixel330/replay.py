#!/usr/bin/env python3
"""Compare already expanded native deliveries. Builds only in disposable copies."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import statistics
import subprocess
import tempfile

MODES = ("bulk", "bursts", "requests")
TEST = "vp8link::tests::energy_path_replay"
HERE = Path(__file__).resolve().parent


def install(core):
    path = core / "olc/olc-client/src/vp8link.rs"
    src = path.read_text()
    fixture = (HERE / "replay.rs").read_text()
    options = []
    transport = (core / "olc/olc-vp8channel/src/transport.rs").read_text()
    if "pub fn set_idle_lab_enabled(" in transport:
        options.append("a.link.transport.set_idle_lab_enabled(true);")
    if "pub fn set_carrier_meter(" in transport:
        options.append("a.link.transport.set_carrier_meter(|_| {});")
    fixture = fixture.replace("// ANDROID_TEST_OPTIONS", "\n    ".join(options))
    for find, insert in [
        ("    struct FakeEngine {", "\n        replay: Mutex<Option<Replay>>,"),
        ("                samples: Mutex::new(Vec::new()),", "\n                replay: Mutex::new(None),"),
        ("        fn write_sample(&self, sample: &[u8]) -> bool {", """
            if let Some(replay) = locked(&self.replay).as_mut() {
                let peer = locked(&self.peer).upgrade().unwrap();
                let handler = locked(&peer.on_frame).clone().unwrap();
                replay.forward(sample, &handler);
                return true;
            }"""),
        ("    const FAKE_RTP_HELD: usize = 4321;", "\n" + fixture),
    ]:
        if src.count(find) != 1:
            raise RuntimeError("Unexpected upstream test fixture: " + find)
        src = src.replace(find, find + insert)
    path.write_text(src)


def build(root, binary, target, instrument=None):
    env = dict(os.environ, CARGO_TARGET_DIR=str(target.resolve()),
               CARGO_PROFILE_RELEASE_LTO="off", CARGO_PROFILE_RELEASE_CODEGEN_UNITS="16")
    with tempfile.TemporaryDirectory() as work:
        src = Path(work) / "core"
        shutil.copytree(root, src, ignore=shutil.ignore_patterns(".git", "target"),
                        copy_function=shutil.copyfile)
        install(src)
        if instrument:
            instrument(src)
        result = subprocess.run(["cargo", "+1.96.0", "test", "--release", "--lib",
                                 "--locked", "-p", "olc-client", "--no-run",
                                 "--message-format=json-render-diagnostics"],
                                cwd=src, env=env, text=True, stdout=subprocess.PIPE, check=True)
        executables = [item["executable"] for item in map(json.loads, result.stdout.splitlines())
                       if item.get("executable") and item["target"]["name"] == "olc_client"]
        if len(executables) != 1:
            raise RuntimeError("Expected one olc-client test executable")
        shutil.copy2(executables[0], binary)


def usage():
    r = resource.getrusage(resource.RUSAGE_CHILDREN)
    return r.ru_utime + r.ru_stime, r.ru_nvcsw + r.ru_nivcsw


def run(binary, mode):
    start, switches = usage()
    proc = subprocess.run([str(binary.resolve()), "--exact", TEST, "--nocapture", "--test-threads=1"],
                          env=dict(os.environ, OBHODUS_WORKLOAD=mode), text=True, timeout=90,
                          stdout=subprocess.PIPE, check=True)
    end, after = usage()
    line, = [l.split("ENERGY_REPLAY ", 1)[1] for l in proc.stdout.splitlines() if "ENERGY_REPLAY " in l]
    data = dict(item.split("=") for item in line.split())
    if data.pop("mode") != mode or "1 passed" not in proc.stdout:
        raise RuntimeError("Incomplete replay")
    return dict({k: int(v) for k, v in data.items()}, cpu_us=round(1e6 * (end - start)), switches=after - switches)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--target", type=Path)
    p.add_argument("--runs", type=int, default=9)
    p.add_argument("sources", nargs="+", help="version=path/to/effective/core")
    args = p.parse_args()
    roots = dict(v.split("=", 1) for v in args.sources)
    if args.runs < 1 or any(not v.isdecimal() for v in roots) or len(roots) != len(args.sources):
        p.error("Unique decimal build labels and a positive run count required")
    args.out.mkdir(parents=True, exist_ok=True)
    bins = {v: args.out / ("host-" + v) for v in roots}
    for v, root in roots.items():
        build(Path(root), bins[v], args.target or args.out / "target")
        print(v, hashlib.sha256(bins[v].read_bytes()).hexdigest(), flush=True)
        for mode in MODES:
            print("warmup", v, mode, run(bins[v], mode), flush=True)
    measure(bins, args.out / "results.csv", args.runs)


def measure(bins, destination, repeats):
    roots = list(bins)
    with destination.open("x", newline="") as output:
        writer = None
        for mode in MODES:
            results = {v: [] for v in roots}
            for repeat in range(repeats):
                order = list(roots)
                shift = repeat % len(order)
                for v in order[shift:] + order[:shift]:
                    row = dict(build=v, mode=mode, trial=repeat, **run(bins[v], mode))
                    if writer is None:
                        writer = csv.DictWriter(output, fieldnames=list(row))
                        writer.writeheader()
                    writer.writerow(row)
                    output.flush()
                    results[v].append(row)
            for metric in ("useful", "virtual_us", "p95_virtual_us", "samples", "carrier_bytes",
                           "rtp_packets", "retrans", "smux_peak"):
                if len({r[metric] for rows in results.values() for r in rows}) != 1:
                    raise RuntimeError("Delivery changed: " + metric)
            for v, rows in results.items():
                print(mode, v, {k: statistics.median(r[k] for r in rows)
                               for k in rows[0] if k not in ("build", "mode", "trial")}, flush=True)


if __name__ == "__main__":
    main()
