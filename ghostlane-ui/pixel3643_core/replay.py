#!/usr/bin/env python3
"""Replay the exact pinned 342 APK source steps, then prove/patch/retest service."""
import os
from pathlib import Path
import subprocess
import sys
import yaml

REPO = Path(__file__).resolve().parents[2]
BASE = "f9247dcf2ba49d99e06dbdf44298572153b608e5"
WORKFLOW = ".github/workflows/android-preview.yml"
assert not sys.flags.optimize
raw = subprocess.check_output(["git", "show", BASE + ":" + WORKFLOW], cwd=REPO)
assert raw == (REPO / WORKFLOW).read_bytes(), "342 preparation must remain exactly pinned"
build = yaml.safe_load(raw)["jobs"]["build"]
env = {k: os.environ[k] for k in ("PATH","HOME","LANG") if k in os.environ}
env.update({k: str(v).replace("${{ github.workspace }}", str(REPO)) for k,v in build["env"].items()})
env["PYTHONDONTWRITEBYTECODE"] = "1"
steps = build["steps"]
names = [s.get("name") for s in steps]
assert names.index("Apply scoped 340 presentation and importer regression") < names.index("Enable R8 for consolidated preview")
for step in steps[names.index("Fetch and verify upstream"):names.index("Enable R8 for consolidated preview")]:
    condition = step.get("if")
    if condition == "github.ref == 'refs/heads/audit/v33-network-stability'":
        continue
    assert condition in (None, "github.ref == 'refs/heads/feature/obhodus-342-account-detail'"), condition
    print(step["name"], flush=True)
    subprocess.run(["bash", "-euo", "pipefail", "-c", step["run"]], env=env,
                   cwd=REPO / step.get("working-directory", "."), check=True)
subprocess.run([sys.executable, REPO / "ghostlane-ui/pixel3643_core/probe.py", REPO / "upstream"], env=env, check=True)
subprocess.run([sys.executable, REPO / "ghostlane-ui/pixel3643_core/prepare_log_gate.py", REPO / "upstream"], env=env, check=True)
subprocess.run(["git","diff","--check"], cwd=REPO / "upstream", check=True)
