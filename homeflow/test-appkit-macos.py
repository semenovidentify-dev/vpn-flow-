"""Verify the actual AppKit application receives a second LaunchServices open.
No TCC grants, database edits or mock app lifecycle.
"""
import json
import pathlib
import re
import subprocess
import time
import urllib.request

app = pathlib.Path.home() / "Applications" / "Home Flow.app"
origin = "http://127.0.0.1:8766"
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
def state():
    with opener.open(origin + "/", timeout=2) as response:
        html = response.read().decode()
    token = re.search(r'const LOCAL_TOKEN="([a-f0-9]{64})";', html).group(1)
    req = urllib.request.Request(origin + "/lab_identity", data=b"{}", headers={"Origin":origin,"X-Home-Flow":token,"Content-Type":"application/json"})
    with opener.open(req, timeout=2) as response:
        return json.load(response)
def wait(predicate):
    until = time.monotonic() + 25
    while time.monotonic() < until:
        try:
            info=state()
            if predicate(info):
                return info
        except (OSError,ValueError,AttributeError,KeyError):
            pass
        time.sleep(.25)
    raise AssertionError("AppKit event not confirmed")
subprocess.run(["/usr/bin/open","-n",str(app),"--args","--homeflow-restart"],check=True)
before=wait(lambda v:v["appkit_ready"])
assert before["bundle_id"] == "media.semenov.homeflow"
assert pathlib.Path(before["bundle_path"]).resolve() == app.resolve()
assert before["running_bundle_id"] == "media.semenov.homeflow",before
subprocess.run(["/usr/bin/open",str(app)],check=True)
after=wait(lambda v:v["reopen_events"]>before["reopen_events"])
assert before["pid"]==after["pid"],"Duplicate host launched"
print("PASS: AppKit ready, exact NSBundle and running-app identity, actual reopen event handled by same PID")

# Direct cross-process read-only probe must not attempt access when denied.
with opener.open(origin + "/", timeout=2) as response:
    html = response.read().decode()
token = re.search(r'const LOCAL_TOKEN="([a-f0-9]{64})";', html).group(1)
def post(path):
    req = urllib.request.Request(origin+path,data=b"{}",headers={"Origin":origin,"X-Home-Flow":token,"Content-Type":"application/json"})
    with opener.open(req, timeout=5) as response:
        return json.load(response)
permission = post("/permission_state")
probe = post("/lab_ax_probe")
assert probe["ok"]
if permission["ax"] == "denied":
    assert probe["status"] == "blocked" and "pid" not in probe, probe
    print("BLOCKED: cross-app AX permission denied; no Finder query attempted.")
else:
    assert probe["status"] in ("pass","failed","unavailable"), probe
    print("Finder IPC probe:", probe["status"], probe.get("ax_code"))
print("PASS: real permission-state and independent Finder diagnostic are consistent.")

# Verify the actual signed app with Apple's Security.framework and codesign.
identity = post("/lab_code_identity")
assert identity["ok"] and identity["self_status"] == 0, identity
assert identity["dynamic_validity"] == 0 and identity["disk_validity"] == 0, identity
assert identity["self_static"]["identifier"] == "media.semenov.homeflow", identity
assert identity["static_identity_matches_disk"], identity
output = subprocess.check_output(["/usr/bin/codesign","-dv","--verbose=4",str(app)],stderr=subprocess.STDOUT).decode()
expected = re.search(r"^CDHash=([a-f0-9]+)$",output,re.M).group(1)
assert expected == identity["self_static"]["cdhash"] == identity["disk"]["cdhash"], identity
print("PASS: live Security.framework validation and static identity match signed bundle; CDHash:",expected)
