#!/usr/bin/env python3
"""Replay the native patch steps from the exact delivery, before rustup/NDK."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import yaml

REPO = Path(__file__).resolve().parents[2]
DELIVERIES = {
    "305": "5ced76afcaaafa4b6866ae528b528b58afb853f2",
    "327": "7e657a51e56d2a788069cdd96f33dc964373b777",
    "328": "ec5aa0d7838f8f5cf9f2fc1ec4b3dff1f2745f53",
    "329": "e664b5240979c369a8a7d3e8d826116a53ce5b11",
    "330": "364f73bbdc85b3e57efbf5656ecfa66c1083e3fa",
}
APP = "9bde5e4c023a96cabc04d43f3a111f9c5d7b433c"
CORE = "b51b37cbe3cb19332cae0e3a7e1c57b81fa19546"


def call(cwd, *args, env=None):
    subprocess.run(args, cwd=cwd, check=True, env=env)


def checkout(path, source, pin):
    path.mkdir()
    call(path, "git", "init", "-q")
    call(path, "git", "fetch", "-q", "--depth=1", source, pin)
    call(path, "git", "checkout", "-q", "--detach", pin)
    if subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=path).decode().strip() != pin:
        raise RuntimeError("Pin mismatch")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", choices=DELIVERIES)
    parser.add_argument("out", type=Path, help="New directory required")
    parser.add_argument("--app", type=Path, help="Optional trusted Ghostlane checkout")
    parser.add_argument("--core", type=Path, help="Optional trusted xray-rust checkout")
    args = parser.parse_args()
    root = args.out.resolve()
    root.mkdir(parents=True, exist_ok=False)
    pin = DELIVERIES[args.version]
    with subprocess.Popen(["git", "archive", pin, "ghostlane-ui", "build",
                           ".github/workflows/android-preview.yml"], cwd=REPO,
                          stdout=subprocess.PIPE) as archive:
        subprocess.run(["tar", "-xf", "-"], cwd=root, stdin=archive.stdout, check=True)
        if archive.wait():
            raise RuntimeError("Full delivery history required")
    job = yaml.safe_load((root / ".github/workflows/android-preview.yml").read_text())["jobs"]["build"]
    if job["env"]["UPSTREAM_COMMIT"] != APP:
        raise RuntimeError("Unexpected app revision")
    checkout(root / "upstream", str(args.app.resolve()) if args.app else
             "https://github.com/ghostlane-project/ghostlane.git", APP)
    checkout(root / "core", str(args.core.resolve()) if args.core else
             "https://github.com/ghostlane-project/xray-rust.git", CORE)
    env = {k: os.environ[k] for k in ("PATH", "HOME", "LANG") if k in os.environ}
    env.update({k: str(v).replace("${{ github.workspace }}", str(root)) for k, v in job["env"].items()})
    env.update(PYTHONDONTWRITEBYTECODE="1", GHOSTLANE_CORE_COMMIT=CORE, src=str(root / "core"),
               VPNFLOW_NATIVE_PATCH=str(root / "ghostlane-ui/native-candidates/vp8-mtslink-stability.patch"))
    for script in ("prepare_arm64_only.py", "prepare_native_candidate.py"):
        call(root, sys.executable, "ghostlane-ui/" + script, "upstream", env=env)
    builder = (root / "upstream/scripts/build-ghostlane-core-android.sh").read_text()
    start = 'test "$(git -C "$src" rev-parse HEAD)" = "$GHOSTLANE_CORE_COMMIT"'
    end = 'rustup toolchain install "$GHOSTLANE_CORE_TOOLCHAIN"'
    body = builder[builder.index(start):builder.index(end)]
    if not body or "git fetch" in body:
        raise RuntimeError("Unexpected patch block")
    (root / "native-steps.sh").write_text(body)
    call(root, "bash", "-euo", "pipefail", "native-steps.sh", env=env)
    call(root / "core", "git", "diff", "--check")
    print("Effective native tree", pin, root / "core")


if __name__ == "__main__":
    main()
