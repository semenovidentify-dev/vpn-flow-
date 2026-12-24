#!/usr/bin/env python3
"""Reconstruct the exact effective native 348 source from verified build 51681109082.
Reconstruct their complete selected native overlays, without Android or release signing.
"""
import os
from pathlib import Path
import subprocess
import sys
import yaml

REPO = Path(__file__).resolve().parents[2]
DELIVERY = {"348": ("9a8486f1cc54214ca10e3585edf44e9fdbf23dd4", "3c1e17bc4ce02035db23ed578fc81af73b8adbfb")}
APP = "9bde5e4c023a96cabc04d43f3a111f9c5d7b433c"
def call(cwd, *args, env=None):
    subprocess.run(args,cwd=cwd,check=True,env=env)
def checkout(path, repo, pin):
    path.mkdir()
    call(path,"git","init","-q")
    call(path,"git","fetch","-q","--depth=1",repo,pin)
    call(path,"git","checkout","-q","--detach",pin)
    assert subprocess.check_output(["git","rev-parse","HEAD"],cwd=path,text=True).strip()==pin
def expand(version,root):
    root.mkdir(parents=True,exist_ok=False)
    pin,core = DELIVERY[version]
    with subprocess.Popen(["git","archive",pin,"ghostlane-ui","build",".github/workflows/android-preview.yml"],cwd=REPO,stdout=subprocess.PIPE) as archive:
        subprocess.run(["tar","-xf","-"],cwd=root,stdin=archive.stdout,check=True)
        assert not archive.wait()
    build = yaml.safe_load((root/".github/workflows/android-preview.yml").read_text())["jobs"]["build"]
    assert build["env"]["UPSTREAM_COMMIT"] == APP
    checkout(root/"upstream","https://github.com/ghostlane-project/ghostlane.git",APP)
    checkout(root/"core","https://github.com/ghostlane-project/xray-rust.git",core)
    env = {k:os.environ[k] for k in ("PATH","HOME","LANG") if k in os.environ}
    env.update({k:str(v).replace("${{ github.workspace }}",str(root)) for k,v in build["env"].items()})
    env.update(PYTHONDONTWRITEBYTECODE="1",GHOSTLANE_CORE_COMMIT=core,src=str(root/"core"),
               VPNFLOW_NATIVE_PATCH=str(root/"ghostlane-ui/native-candidates/vp8-mtslink-stability.patch"))
    for script in ("prepare_arm64_only.py","prepare_native_candidate.py","pixel3643_dns/prepare_dns_builder.py"):
        call(root,sys.executable,"ghostlane-ui/"+script,"upstream",env=env)
    builder = (root/"upstream/scripts/build-ghostlane-core-android.sh").read_text()
    start = 'test "$(git -C "$src" rev-parse HEAD)" = "$GHOSTLANE_CORE_COMMIT"'
    end = 'rustup toolchain install "$GHOSTLANE_CORE_TOOLCHAIN"'
    body = builder[builder.index(start):builder.index(end)]
    assert body and "git fetch" not in body and "$cargo_ test" not in body
    (root/"native-steps.sh").write_text(body)
    call(root,"bash","-euo","pipefail","native-steps.sh",env=env)
    call(root/"core","git","diff","--check")
    assert "pixel342_a_survives_silent_aaaa" in (root/"core/olc/olc-net/src/resolver.rs").read_text()
    assert "a_wait_on_a_connection_the_session_took_down_asks_for_no_rejoin" in (root/"core/olc/olc-jitsi/src/reissue.rs").read_text()
    return root/"core"

if __name__=="__main__":
    assert len(sys.argv)==2 and not sys.flags.optimize
    core=expand("348",Path(sys.argv[1]).resolve())
    print("OBHODUS_348_NATIVE_REPLAY PASS", core)
