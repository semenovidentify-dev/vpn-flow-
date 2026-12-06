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
assert before["host_protocol"] == "24.1"
assert pathlib.Path(before["bundle_path"]).resolve() == app.resolve()
assert before["running_bundle_id"] == "media.semenov.homeflow",before
subprocess.run(["/usr/bin/open",str(app)],check=True)
after=wait(lambda v:v["reopen_events"]>before["reopen_events"])
assert before["pid"]==after["pid"],"Duplicate host launched"
print("PASS: AppKit ready, exact NSBundle and running-app identity, actual reopen event handled by same PID")

# Explicit read-only query checks real IPC independently of the reported trust.
# The result cannot be counted as a cross-app success unless AX responds.
with opener.open(origin + "/", timeout=2) as response:
    html = response.read().decode()
token = re.search(r'const LOCAL_TOKEN="([a-f0-9]{64})";', html).group(1)
def post(path):
    req = urllib.request.Request(origin+path,data=b"{}",headers={"Origin":origin,"X-Home-Flow":token,"Content-Type":"application/json"})
    with opener.open(req, timeout=5) as response:
        return json.load(response)
permission = post("/permission_state")
probe = post("/lab_ax_probe")
assert probe["ok"] and isinstance(probe["trust_before"],bool) and isinstance(probe["trust_after"],bool), probe
assert probe["status"] in ("pass","blocked","failed","unavailable"), probe
assert isinstance(after["frontmost_pid"],int) and after["frontmost_pid"] >= 0, after
if probe["status"] == "pass":
    assert probe["attempted"] and probe["ax_code"] == 0 and probe["windows"] >= 0, probe
    print("PASS: actual Finder AX read succeeded; trust:",probe["trust_before"],probe["trust_after"])
elif probe["status"] == "blocked":
    assert probe["attempted"] and probe["ax_code"] == -25211, probe
    print("BLOCKED: real Finder AX request returned -25211; trust:",probe["trust_before"],probe["trust_after"])
elif probe["status"] == "failed":
    assert probe["attempted"] and isinstance(probe["ax_code"],int), probe
    print("NOT CONFIRMED: real Finder AX query returned",probe["ax_code"],"; trust:",probe["trust_before"],probe["trust_after"])
else:
    assert not probe["attempted"], probe
    print("NOT TESTED: Finder is unavailable")
print("Permission snapshot:",permission["ax"],permission["screen"],"; direct AppKit frontmost PID:",after["frontmost_pid"])
print("PASS: diagnostic classifies actual AX response separately from trust state.")
# Verify the actual signed app with Apple's Security.framework and codesign.
identity = post("/lab_code_identity")
assert identity["ok"] and identity["self_status"] == 0, identity
assert identity["dynamic_validity"] == 0 and identity["disk_validity"] == 0, identity
assert identity["self_static"]["identifier"] == "media.semenov.homeflow", identity
# Do not accept the truthy integer 1: the installer requires a JSON boolean.
assert identity["static_identity_matches_disk"] is True, identity
output = subprocess.check_output(["/usr/bin/codesign","-dv","--verbose=4",str(app)],stderr=subprocess.STDOUT).decode()
expected = re.search(r"^CDHash=([a-f0-9]+)$",output,re.M).group(1)
assert expected == identity["self_static"]["cdhash"] == identity["disk"]["cdhash"], identity
print("PASS: live Security.framework validation and static identity match signed bundle; CDHash:",expected)
