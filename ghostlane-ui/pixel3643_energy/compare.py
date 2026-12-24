#!/usr/bin/env python3
"""Compare exactly expanded 337/342 app/native timers, loops, power and route paths.
No device, production room, credentials, signing, or APK generation.
"""
from pathlib import Path
import difflib
import hashlib
import os
import re
import subprocess
import sys
import yaml

REPO = Path(__file__).resolve().parents[2]
DELIVERIES = {
    "337": ("036b183e89cfadab88dc2728c9897436abe940cc", "draft/obhodus-334-smart-connection"),
    "342": ("f9247dcf2ba49d99e06dbdf44298572153b608e5", "feature/obhodus-342-account-detail"),
}
A = "sharedUI/src/androidMain/kotlin/org/olcbox/app/"
C = "sharedUI/src/commonMain/kotlin/org/olcbox/app/"
SERVICE = A+"vpn/service/OlcboxVpnService.kt"
STATE = A+"vpn/service/OlcboxVpnState.kt"
FILES = [
    SERVICE, STATE, A+"vpn/service/engine/RustEngineSession.kt", A+"vpn/service/engine/RustLiveness.kt",
    A+"vpn/SmartConnectionService334.kt", A+"vpn/SmartNetworkObserver334.kt", C+"vpn/SmartConnection334.kt",
    C+"vpn/rooms/OlcrtcRoomKeeper.kt", C+"net/TunnelVerifier.kt", C+"net/OlcrtcDirectRules.kt",
    C+"log/RoutineRtcJournal.kt", C+"data/model/RoutingSettings.kt", C+"ui/features/home/HomeScreenModel.kt",
    C+"ui/features/home/HomeScreenContent.kt", A+"ui/activities/AndroidMainScreen.kt"
]
HOT_DIRS = ["olc/olc-kcp/src","olc/olc-vp8channel/src","olc/olc-smux/src","olc/olc-mtslink/src",
            "olc/olc-net/src","olc/olc-client/src","olc/olc-rtc/src","olc/olc-jitsi/src"]
TERMS = re.compile(r"WATCHDOG|POWER_SAMPLE|WAKE_LOCK|EXPIR|NETWORK_LOSS|NETWORK_STABILITY|RECONNECT|RETRY|POLL|HEARTBEAT|KEEPALIVE|ANNOUNCE|PRESENCE|DEBOUNCE|BACKLOG|PING|READY_TIMEOUT", re.I)

def expand_app(version,root):
    root.mkdir(parents=True,exist_ok=False)
    pin, branch = DELIVERIES[version]
    with subprocess.Popen(["git","archive",pin,"ghostlane-ui","build",".github/workflows/android-preview.yml"],cwd=REPO,stdout=subprocess.PIPE) as archive:
        subprocess.run(["tar","-xf","-"],cwd=root,stdin=archive.stdout,check=True)
        assert not archive.wait()
    job = yaml.safe_load((root/".github/workflows/android-preview.yml").read_text())["jobs"]["build"]
    assert job["env"]["UPSTREAM_COMMIT"] == "9bde5e4c023a96cabc04d43f3a111f9c5d7b433c"
    env = {k:os.environ[k] for k in ("PATH","HOME","LANG") if k in os.environ}
    env.update({k:str(v).replace("${{ github.workspace }}",str(root)) for k,v in job["env"].items()})
    env["PYTHONDONTWRITEBYTECODE"]="1"
    steps=job["steps"]
    names=[s.get("name") for s in steps]
    for step in steps[names.index("Fetch and verify upstream"):names.index("Enable R8 for consolidated preview")]:
        condition=step.get("if")
        if condition=="github.ref == 'refs/heads/audit/v33-network-stability'":
            continue
        assert condition in (None, "github.ref == 'refs/heads/"+branch+"'"), condition
        subprocess.run(["bash","-euo","pipefail","-c",step["run"]], env=env,
                       cwd=root/step.get("working-directory","."),check=True,stdout=subprocess.DEVNULL)
    return root/"upstream"

def hash_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else "missing"

def changed_files(a,b,base):
    files={p.relative_to(a).as_posix() for p in (a/base).rglob("*.rs")}
    files|={p.relative_to(b).as_posix() for p in (b/base).rglob("*.rs")}
    changes=[p for p in sorted(files) if hash_file(a/p)!=hash_file(b/p)]
    print("NATIVE_TREE",base,"total",len(files),"changed",len(changes))
    for p in changes:
        print("NATIVE_CHANGED",p)

def constants(p):
    for line in p.read_text().splitlines():
        if TERMS.search(line) and re.search(r"\bconst\s+(val\s+)?\w+\b",line):
            print("  CONST",line.strip())

def counters(p):
    s=p.read_text()
    for pattern in ("delay(", "scope.launch", "while (", "refreshWakeLock(", "registerReceiver(", "registerNetworkCallback(",
                    "LogScrubber.default.scrub(", "Log.v(", "verifyTunnel(", "VpnService.prepare(", "waitReady("):
        n=s.count(pattern)
        if n: print("  COUNT",pattern,n)

def main(out):
    old=expand_app("337",out/"app337")
    new=expand_app("342",out/"app342")
    for p in FILES:
        if not (old/p).is_file() or not (new/p).is_file():
            print("APP_MISSING",p); continue
        different=hash_file(old/p)!=hash_file(new/p)
        print("APP_SOURCE",p,"DIFF" if different else "SAME")
        if p in (SERVICE,STATE,A+"vpn/SmartConnectionService334.kt",A+"vpn/SmartNetworkObserver334.kt",
                 A+"vpn/service/engine/RustEngineSession.kt",C+"vpn/rooms/OlcrtcRoomKeeper.kt",
                 C+"net/TunnelVerifier.kt"):
            for name,root in [("337",old),("342",new)]:
                print("VERSION",name,p)
                constants(root/p)
                counters(root/p)
        if different and p in (SERVICE,STATE,A+"vpn/SmartConnectionService334.kt",
                                 A+"vpn/service/engine/RustEngineSession.kt",C+"log/RoutineRtcJournal.kt"):
            lines=list(difflib.unified_diff((old/p).read_text().splitlines(),(new/p).read_text().splitlines(),
                                           fromfile="337/"+p,tofile="342/"+p,n=1))
            for line in lines: print("APP_DIFF",line)
    subprocess.run([sys.executable, REPO/"ghostlane-ui/pixel3643_dns/expand.py",out/"native"],check=True)
    a=out/"native/337/core"; b=out/"native/342/core"
    for base in HOT_DIRS: changed_files(a,b,base)
    for p in ("olc/olc-jitsi/src/session.rs","olc/olc-jitsi/src/bridge.rs","olc/olc-jitsi/src/join.rs",
              "olc/olc-vp8channel/src/channel.rs","olc/olc-vp8channel/src/transport.rs",
              "olc/olc-mtslink/src/session.rs","olc/olc-net/src/resolver.rs"):
        for name,root in (("337",a),("342",b)):
            if (root/p).is_file():
                print("NATIVE_VERSION",name,p); constants(root/p)
    print("OBHODUS_ENERGY_SCOPE_COMPARE PASS")

if __name__=="__main__":
    assert len(sys.argv)==2 and not sys.flags.optimize
    main(Path(sys.argv[1]).resolve())
