#!/usr/bin/env python3
"""Compare the effective native sources from the signed 337/342 app deliveries.
Reconstruct their complete selected native overlays, without Android or release signing.
"""
import os
from pathlib import Path
import subprocess
import sys
import yaml

REPO = Path(__file__).resolve().parents[2]
DELIVERY = {
    "337": ("036b183e89cfadab88dc2728c9897436abe940cc", "b51b37cbe3cb19332cae0e3a7e1c57b81fa19546"),
    "342": ("f9247dcf2ba49d99e06dbdf44298572153b608e5", "3c1e17bc4ce02035db23ed578fc81af73b8adbfb"),
}
APP = "9bde5e4c023a96cabc04d43f3a111f9c5d7b433c"
HOT = [
    "olc/olc-vp8channel/src/channel.rs",
    "olc/olc-vp8channel/src/transport.rs",
    "olc/olc-vp8channel/src/writer.rs",
    "olc/olc-vp8channel/src/vp9.rs",
    "olc/olc-kcp/src/kcp.rs",
    "olc/olc-mtslink/src/session.rs",
    "olc/olc-rtc/src/peer.rs",
    "olc/olc-net/src/resolver.rs",
]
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
    for script in ("prepare_arm64_only.py","prepare_native_candidate.py"):
        call(root,sys.executable,"ghostlane-ui/"+script,"upstream",env=env)
    builder = (root/"upstream/scripts/build-ghostlane-core-android.sh").read_text()
    start = 'test "$(git -C "$src" rev-parse HEAD)" = "$GHOSTLANE_CORE_COMMIT"'
    end = 'rustup toolchain install "$GHOSTLANE_CORE_TOOLCHAIN"'
    body = builder[builder.index(start):builder.index(end)]
    assert body and "git fetch" not in body and "$cargo_ test" not in body
    (root/"native-steps.sh").write_text(body)
    call(root,"bash","-euo","pipefail","native-steps.sh",env=env)
    call(root/"core","git","diff","--check")
    # Local overlays never touched the actual resolver source at either pin.
    call(root/"core","git","diff","--exit-code","--","olc/olc-net/src/resolver.rs")
    return root/"core"

if __name__=="__main__":
    assert len(sys.argv)==2 and not sys.flags.optimize
    out=Path(sys.argv[1]).resolve()
    old=expand("337",out/"337")
    new=expand("342",out/"342")
    for p in HOT:
        a=subprocess.check_output(["git","hash-object",p],cwd=old,text=True).strip()
        b=subprocess.check_output(["git","hash-object",p],cwd=new,text=True).strip()
        print("EFFECTIVE_HOT",p,"SAME" if a==b else "DIFF",a,b)
