"""Exercise the same paused-clock scheduling choices on both builds, exclusively in temporary host fixtures."""
import csv
import os
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pixel330"))
import replay
import queue_probe


def instrument(src):
    queue_probe.instrument(src)
    # A timer tick and an inbound response may become ready together. Use
    # matched Tokio random streams for the standard select! tie breaker.
    queue_probe.insert(src / "olc/olc-client/src/vp8link.rs",
                       "#[tokio::test(start_paused = true)]\nasync fn energy_path_replay() {",
                       """#[test]
fn energy_path_replay() {
    let choice = std::env::var("PAIR_SEED").unwrap();
    let seed = tokio::runtime::RngSeed::from_bytes(choice.as_bytes());
    tokio::runtime::Builder::new_current_thread()
        .enable_all().start_paused(true).rng_seed(seed)
        .build().unwrap().block_on(energy_path_body());
}

async fn energy_path_body() {""")


def run(base, candidate, out):
    out.mkdir(exist_ok=False)
    rows = []
    # Expose RngSeed on the pinned version only for these host binaries.
    os.environ["RUSTFLAGS"] = "-Dwarnings --cfg tokio_unstable"
    for version, src in ((331, base), (332, candidate)):
        with tempfile.TemporaryDirectory() as work:
            binary = out / f"host-{version}"
            replay.build(src, binary, Path(work), instrument)
    for seed in range(8):
        os.environ["PAIR_SEED"] = str(seed)
        for delay in (0, 20, 50, 100):
            for link in ("clean", "loss"):
                for version in ((331, 332) if seed % 2 == 0 else (332, 331)):
                    binary = out / f"host-{version}"
                    values = replay.run(binary, f"{delay}_512_{link}_off")
                    assert values["useful"] == 24 * 1024**2 and values["removed"] == 0
                    row = dict(build=version, seed=seed, one_way_ms=delay, link=link, **values)
                    print("LINK", row, flush=True)
                    rows.append(row)
    with (out / "link.csv").open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    assert len(rows) == 128
    for left, right in zip(rows[::2], rows[1::2], strict=True):
        assert {left["build"], right["build"]} == {331, 332}
        for metric in left:
            if metric not in ("build", "cpu_us", "switches"):
                assert left[metric] == right[metric], (metric, left, right)
    print("332 eight delivery profiles, eight matched schedules each PASS")


if __name__ == "__main__":
    if len(sys.argv) != 4 or sys.flags.optimize:
        raise SystemExit("use <331 core> <332 core> <new output directory>, assertions enabled")
    run(*(Path(path).resolve() for path in sys.argv[1:]))
