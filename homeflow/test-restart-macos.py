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
    with opener.open(req, timeout=1.5) as response:
        return response.read().decode()

def session():
    html = request("/")
    assert "<title>Home Flow V24 audit</title>" in html
    token = re.search(r'const LOCAL_TOKEN="([a-f0-9]{64})";', html).group(1)
    info = json.loads(request("/lab_identity", token))
    assert info["ok"] and info["version"] == "24" and info["host_protocol"] == "24.1" and info["appkit_ready"]
    assert pathlib.Path(info["path"]).resolve() == app.resolve()
    return token, int(info["pid"])

def wait_session(old=None):
    until = time.monotonic() + 22
    while time.monotonic() < until:
        try:
            token, pid = session()
            if old is None or (token != old[0] and pid != old[1]):
                return token, pid
        except (OSError, ValueError, AttributeError, KeyError):
            pass
        time.sleep(.25)
    raise AssertionError("Expected new application session did not appear")

def signature():
    return subprocess.check_output(["/usr/bin/codesign", "-dv", "--verbose=4", str(app)],
                                   stderr=subprocess.STDOUT).decode().split("CDHash=")[1].splitlines()[0]

subprocess.run(["/usr/bin/open", "-n", str(app), "--args", "--homeflow-restart"], check=True)
old = wait_session()
before = signature()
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
print("Current-process read-only permissions:", state["ax"], state["screen"])
request("/exit", new[0])
