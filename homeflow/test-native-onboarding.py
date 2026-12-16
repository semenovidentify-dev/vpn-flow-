"""Public-source CI smoke test; disposable macOS runner only.
Does not read user data, capture a screen, grant/reset TCC, or change Gatekeeper.
Launches an ad-hoc-signed app with the production bundle ID and checks the
same HTTP endpoints used by the app UI and installer. Never logs session tokens.
"""
import json
import os
import pathlib
import plistlib
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request

assert os.environ.get("GITHUB_ACTIONS") == "true", "CI-only"
assert os.uname().sysname == "Darwin" and os.uname().machine == "arm64"
app = pathlib.Path.home() / "Applications" / "Home Flow.app"
state = pathlib.Path.home() / "Library/Application Support/Home Flow"
base = "http://127.0.0.1:8766"
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
def request(path, token=None, body=None):
    data = None if body is None else json.dumps(body).encode()
    headers = {} if token is None else {"X-Home-Flow": token, "Origin": base, "Content-Type": "application/json"}
    with opener.open(urllib.request.Request(base + path, data=data, headers=headers), timeout=5) as r:
        return r.read()
def post(path, token, body=None):
    return json.loads(request(path, token, {} if body is None else body))
def session():
    found = re.findall(rb'(?m)^const LOCAL_TOKEN="([a-f0-9]{64})";$', request("/"))
    assert len(found) == 1, "token placeholder missing or ambiguous"
    return found[0].decode()
def await_host(previous=None):
    deadline = time.monotonic() + 45
    last = "no response"
    while time.monotonic() < deadline:
        try:
            token = session()
            ident = post("/lab_identity", token)
            if ident.get("appkit_ready") is not True:
                last = "AppKit not ready"
            elif previous is not None and ident.get("pid") == previous[0]:
                last = "previous PID still active"
            else:
                assert ident["ok"] and ident["host_protocol"] == "24.1"
                assert ident["build_id"] == "24.1-audit.10"
                assert ident["bundle_id"] == ident["running_bundle_id"] == "media.semenov.homeflow"
                assert ident["bundle_path"] == ident["path"] == str(app)
                assert ident["permission_target_ok"], ident.get("permission_target_error")
                code = post("/lab_code_identity", token)
                assert code["ok"] and code["self_status"] == 0
                assert code["dynamic_validity"] == code["disk_validity"] == 0
                assert code["static_identity_matches_disk"] is True
                cdhash = code["self_static"]["cdhash"]
                assert code["disk"]["cdhash"] == cdhash
                owners = subprocess.check_output(["/usr/sbin/lsof", "-nP", "-a", "-p", str(ident["pid"]), "-iTCP:8766", "-sTCP:LISTEN", "-t"], text=True).split()
                assert str(ident["pid"]) in owners
                return ident["pid"], token, cdhash
        except (OSError, urllib.error.URLError, subprocess.CalledProcessError) as e:
            last = type(e).__name__
        time.sleep(0.5)
    raise AssertionError("Native host launch timed out: " + last)
assert not app.exists() and not app.is_symlink() and not state.exists(), "Existing Home Flow must not be touched"
assert subprocess.run(["/usr/sbin/lsof", "-nP", "-iTCP:8766", "-sTCP:LISTEN"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 1
(app / "Contents/MacOS").mkdir(parents=True)
exe = app / "Contents/MacOS/HomeFlow"
shutil.copy2(sys.argv[1], exe)
with (app / "Contents/Info.plist").open("wb") as f:
    plistlib.dump({"CFBundleIdentifier": "media.semenov.homeflow", "CFBundleExecutable": "HomeFlow", "CFBundleName": "Home Flow", "CFBundleDisplayName": "Home Flow", "CFBundlePackageType": "APPL", "CFBundleShortVersionString": "24.1", "CFBundleVersion": "24.1.10", "HomeFlowBuildID": "24.1-audit.10", "HomeFlowHostProtocol": "24.1", "LSUIElement": True, "NSAppleEventsUsageDescription": "Home Flow automation", "NSScreenCaptureUsageDescription": "Screen capture when requested"}, f)
subprocess.run(["/usr/bin/codesign","--force","--sign","-",str(app)],check=True)
subprocess.run(["/usr/bin/codesign","--verify","--deep","--strict",str(app)],check=True)
try:
    subprocess.run(["/usr/bin/open","-n",str(app),"--args","--homeflow-restart"],check=True)
    first = await_host()
    print("PASS real LaunchServices, process identity, code identity and permission target")
    library = state / "Voice-v1"
    library.mkdir(mode=0o700)
    catalog = library / "catalog.json"
    catalog.write_text('{"schema_version":1,"clips":[]}')
    catalog.chmod(0o600)
    assert post("/voice_import",first[1],{"name":"catalog.json"})["schema_version"] == 1
    print("PASS local authenticated import of disposable catalog")
    music = post("/music_connections", first[1], {"action":"status"})
    assert music["ok"] and not music["lan_enabled"] and "url" not in music
    assert not post("/music_connections", first[1], {"action":"reveal"})["android_url"]
    assert post("/music_connections", first[1], {"action":"reveal"})["local_url"].startswith(base+"/music#")
    assert post("/audio_outputs", first[1])["ok"] in (True,False)
    print("PASS real loopback control, disabled LAN, local link and Core Audio query")
    p = post("/permission_state", first[1])
    assert p["ok"] and p["ax"] in ("granted", "denied") and p["screen"] in ("granted", "denied")
    # Open only fixed settings panes; do not grant any permission.
    for kind, state_name in (("accessibility","ax"), ("screen","screen"), ("automation_settings",None)):
        result = post("/permissions_step", first[1], {"kind":kind})
        assert result["ok"], result.get("error")
        expected = "granted" if state_name is not None and p[state_name] == "granted" else "requested"
        assert result["status"] == expected, result.get("status")
    for kind in ("open_screen","open_accessibility"):
        assert post("/permissions_step", first[1], {"kind":kind})["status"] == "settings_opened"
    deadline = time.monotonic()+10
    while time.monotonic()<deadline:
        if subprocess.run(["/usr/bin/pgrep","-x","System Settings"],stdout=subprocess.DEVNULL).returncode==0:
            break
        time.sleep(.25)
    else:
        raise AssertionError("System Settings process did not appear")
    print("PASS privacy action / System Settings process (no TCC grant)")
    p = post("/restart",first[1])
    assert p["ok"] and p["status"] == "restart_scheduled"
    second = await_host(first)
    assert second[0] != first[0] and second[1] != first[1] and second[2] == first[2]
    try:
        post("/permission_state", first[1])
        raise AssertionError("superseded session accepted")
    except urllib.error.HTTPError as e:
        assert e.code == 403
    print("PASS actual restart and rejection of previous session")
    assert post("/exit", second[1])["ok"]
finally:
    # Only the disposable runner's exact app started by this test; do not
    # issue generic process-name kills or touch TCC databases.
    try:
        token = session()
        ident = post("/lab_identity",token)
        if ident.get("bundle_path") == str(app) and ident.get("build_id") == "24.1-audit.10":
            post("/exit",token)
    except Exception:
        pass

subprocess.run([sys.executable,"test-sealed-host.py"],check=True)
