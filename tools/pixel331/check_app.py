"""Replay only the pinned app preparation up to the 329/330 power step."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys

import yaml

REPO = Path(__file__).resolve().parents[2]
PIN = "364f73bbdc85b3e57efbf5656ecfa66c1083e3fa"


def main(root):
    root.mkdir()
    with subprocess.Popen(["git", "archive", PIN, "ghostlane-ui", "build",
                           ".github/workflows/android-preview.yml"], cwd=REPO,
                          stdout=subprocess.PIPE) as archive:
        subprocess.run(["tar", "-xf", "-"], cwd=root, stdin=archive.stdout, check=True)
        if archive.wait():
            raise RuntimeError("Need complete 330 delivery")
    raw = (root / ".github/workflows/android-preview.yml").read_bytes()
    if hashlib.sha256(raw).hexdigest() != "c742c30d4030a8bbe45ccae53b5e13bc80096ce2bc65a3cf33c74bb0d0eb5de9":
        raise RuntimeError("Unexpected 330 workflow")
    job = yaml.safe_load(raw)["jobs"]["build"]
    env = {k: os.environ[k] for k in ("PATH", "HOME", "LANG") if k in os.environ}
    env.update({k: str(v).replace("${{ github.workspace }}", str(root)) for k, v in job["env"].items()})
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    steps = job["steps"]
    names = [s.get("name") for s in steps]
    for step in steps[names.index("Fetch and verify upstream"):
                      names.index("Apply 329 passive battery and power journal export") + 1]:
        if "audit/v33-network-stability" in step.get("if", ""):
            continue
        print(step["name"], flush=True)
        subprocess.run(["bash", "-euo", "pipefail", "-c", step["run"]], env=env,
                       cwd=root / step.get("working-directory", "."), check=True)
    subprocess.run([sys.executable, REPO / "ghostlane-ui/pixel3631/prepare_power.py", root / "upstream"],
                   env=env, check=True)
    subprocess.run(["git", "diff", "--check"], cwd=root / "upstream", check=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
