#!/usr/bin/env python3
"""Opt-in 318 native preflight, AFTER the complete 315 tree. No CI dispatch."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import sys

BASE = Path(__file__).resolve().parent
PIN = "b51b37cbe3cb19332cae0e3a7e1c57b81fa19546"
PREFIX = "olc/olc-vp8channel/src/"
CANDIDATES = {
    "3611": ("pixel3611/prepare_short_batch_stack.py", ("channel.rs", "wire.rs"), {
        "wire.rs": ("pixel3611_stack_and_fallback_match_full_batch_parser",
                    "pixel3611_callback_order_and_non_udp_entries_preserved"),
    }),
    "3612": ("pixel3612/prepare_idle_reservation_once.py", ("channel.rs", "writer.rs"), {
        "channel.rs": ("pixel3612_reservation_matches_reference_across_lifecycle_and_work",),
    }),
}


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args])


def snapshot(root):
    names = git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
    result = {}
    for raw in set(names.split(b"\0")) - {b""}:
        name = raw.decode("utf-8")
        path = root / name
        if path.is_file():
            result[name] = digest(path.read_bytes())
    return result


def manifest(selected):
    paths = [Path(__file__).name, "preflight_315.py",
             "pixel3592/prepare_empty_sample_classification.py",
             "pixel3588/prepare_idle_keepalive_lab.py",
             "pixel3593/prepare_adaptive_idle_lab.py"]
    paths += [CANDIDATES[key][0] for key in selected]
    identity = PIN + "\n" + ",".join(selected) + "\n"
    for name in paths:
        identity += name + "\0" + digest((BASE / name).read_bytes()) + "\n"
    return digest(identity.encode())


def apply(root, selected):
    require(git(root, "rev-parse", "HEAD").decode().strip() == PIN, "wrong native pin")
    channel = root / (PREFIX + "channel.rs")
    writer = root / (PREFIX + "writer.rs")
    wire = root / (PREFIX + "wire.rs")
    c, w, v = (p.read_text() for p in (channel, writer, wire))
    require("mod pixel3592_empty_sample_tests" in c and "mod pixel3589_epoch_energy_tests" in c,
            "missing 314/315 base")
    require("fn idle_reservation(&self) -> (u32, bool)" in c and
            "250_000_000i64 / frame_interval" in w, "missing adaptive 315 base")
    require("validated_datagram_batch" not in c + v, "3518 conflicts with 3611")
    require("pixel3611_batch_stack_tests" not in v and
            "pixel3612_idle_reservation_tests" not in c, "318 already applied")
    for key in selected:
        script, scope, tests = CANDIDATES[key]
        before = snapshot(root)
        subprocess.run([sys.executable, str(BASE / script), str(root)], check=True)
        after = snapshot(root)
        changed = {p for p in before.keys() | after.keys() if before.get(p) != after.get(p)}
        require(changed == {PREFIX + name for name in scope},
                f"{key}: unexpected file scope {sorted(changed)}")
        for name, methods in tests.items():
            source = (root / (PREFIX + name)).read_text()
            for method in methods:
                require(source.count("fn " + method + "(") == 1,
                        f"{key}: missing/duplicate test {method}")
        subprocess.run(["git", "-C", str(root), "diff", "--check", "HEAD"], check=True)
        print("OBHODUS_318_NATIVE_SCOPE PASS", key)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", choices=CANDIDATES, action="append", required=True)
    parser.add_argument("--manifest", action="store_true")
    parser.add_argument("tree", type=Path, nargs="?")
    args = parser.parse_args()
    require(not sys.flags.optimize, "assertions required by candidate overlays")
    require(len(set(args.candidate)) == len(args.candidate), "duplicate candidate")
    selected = sorted(args.candidate)
    require(args.manifest == (args.tree is None), "provide --manifest OR a disposable tree")
    identity = manifest(selected)
    if args.tree is not None:
        apply(args.tree.resolve(), selected)
    print("OBHODUS_318_NATIVE_MANIFEST", ",".join(selected), identity)


if __name__ == "__main__":
    main()
