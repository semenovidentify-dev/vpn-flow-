"""Run the actual signed macOS application, not a mock HTTP server.
No interactive TCC prompts, no permission grants or resets, no credentials.
"""
import json
import os
import pathlib
import re
import subprocess
import time
import urllib.error
import urllib.request

app = pathlib.Path.home() / "Applications" / "Home Flow.app"
origin = "http://127.0.0.1:8766"
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

def request(path, token=None):
    if token is None:
        req = urllib.request.Request(origin + path)
    else:
        req = urllib.request.Request(origin + path, data=b"{}", headers={
            "Origin": origin, "X-Home-Flow": token, "Content-Type": "application/json"})
    with opener.open(req, timeout=3.5) as response:
        return response.read().decode()

class NotReady(Exception):
    pass

def session():
    html = request("/")
    if "<title>Home Flow 24.1</title>" not in html:
        raise NotReady("Another listener answered during Home Flow restart")
    token = re.search(r'const LOCAL_TOKEN="([a-f0-9]{64})";', html).group(1)
    info = json.loads(request("/lab_identity", token))
    # HTTP starts before the AppKit delegate finishes launching. This is a
    # documented startup phase in main.go/native_lifecycle_darwin.go, not a
    # ready session. Keep all other identity checks strict and never log token.
    assert info.get("ok") is True, "Identity endpoint failed"
    assert info.get("version") == "24", "Unexpected host version"
    assert info.get("host_protocol") == "24.1", "Unexpected host protocol"
    assert pathlib.Path(info["path"]).resolve() == app.resolve(), "Unexpected app path"
    assert type(info.get("appkit_ready")) is bool, "Invalid AppKit readiness type"
    if not info["appkit_ready"]:
        raise NotReady("HTTP started before AppKit finished launching")
    assert info.get("bundle_id") == "media.semenov.homeflow", "Unexpected main bundle ID"
    assert info.get("running_bundle_id") == "media.semenov.homeflow", "Unexpected running bundle ID"
    return token, int(info["pid"])

def wait_session(old=None):
    until = time.monotonic() + 22
    reason = "no HTTP session"
    while time.monotonic() < until:
        try:
            token, pid = session()
            if old is None or (token != old[0] and pid != old[1]):
                return token, pid
            reason = "old PID or token still active"
        except NotReady as error:
            reason = str(error)
        except (OSError, ValueError, AttributeError, KeyError) as error:
            reason = type(error).__name__
        time.sleep(.25)
    raise AssertionError("Expected new application session did not appear: " + reason)

def signature():
    return subprocess.check_output(["/usr/bin/codesign", "-dv", "--verbose=4", str(app)],
                                   stderr=subprocess.STDOUT).decode().split("CDHash=")[1].splitlines()[0]

subprocess.run(["/usr/bin/open", "-n", str(app), "--args", "--homeflow-restart"], check=True)
old = wait_session()
before = signature()
prior_permissions = json.loads(request("/permission_state", old[0]))
assert prior_permissions["ok"] and all(prior_permissions[k] in ("granted", "denied") for k in ("ax", "screen"))
assert json.loads(request("/restart", old[0]))["status"] == "restart_scheduled"
new = wait_session(old)
try:
    os.kill(old[1], 0)
except ProcessLookupError:
    pass
else:
    raise AssertionError("Old PID still exists")
assert signature() == before
try:
    request("/permission_state", old[0])
except urllib.error.HTTPError as error:
    assert error.code == 403
else:
    raise AssertionError("Old token accepted")
state = json.loads(request("/permission_state", new[0]))
assert state["ok"] and state["ax"] in ("granted", "denied") and state["screen"] in ("granted", "denied")
print("PASS: real macOS app restarted; new PID, new token, old PID stopped, signature unchanged.")
for permission in ("ax", "screen"):
    assert state[permission] == prior_permissions[permission], f"Permission changed after same-signature restart: {permission}"
print("PASS: permission state unchanged across same-signature restart:", state["ax"], state["screen"])
if state["ax"] != "granted" or state["screen"] != "granted":
    print("NOT TESTED: persistence of actual grants for denied services; requires an authorized Mac")
# Exercise the actual installed process lifecycle with authenticated tab events.
def tab(action, id):
    req = urllib.request.Request(origin+"/tab_lifecycle",data=json.dumps({"action":action,"id":id}).encode(),headers={"Origin":origin,"X-Home-Flow":new[0],"Content-Type":"application/json"})
    with opener.open(req,timeout=2) as response:
        assert response.status == 204
tab("open","a"*32)
tab("open","b"*32)
tab("close","a"*32)
time.sleep(8.5)
assert session()==new, "Closed with another tab open"
tab("close","b"*32)
time.sleep(.5)
tab("open","c"*32)
time.sleep(8.5)
assert session()==new, "Reload did not cancel shutdown"
tab("close","c"*32)
until=time.monotonic()+15
while time.monotonic()<until:
    try: os.kill(new[1],0)
    except ProcessLookupError: break
    time.sleep(.25)
else: raise AssertionError("Process still alive after last tab close")
assert signature()==before
print("PASS: actual host exits after last tab closes, survives reload and other open tab; signature unchanged.")

