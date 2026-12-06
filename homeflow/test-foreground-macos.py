"""Actual foreground transition regression on a macOS CI GUI session.

Use a separate fresh AppKit process as a reference. No Accessibility grants,
no window titles, no Apple Events, no session token logging.
"""
import json
import os
import pathlib
import re
import subprocess
import tempfile
import time
import urllib.request

origin = "http://127.0.0.1:8766"
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

def state():
    with opener.open(origin + "/", timeout=3) as response:
        html = response.read().decode()
    token = re.search(r'const LOCAL_TOKEN="([a-f0-9]{64})";', html).group(1)
    req = urllib.request.Request(origin + "/lab_identity", data=b"{}", headers={
        "Origin": origin, "X-Home-Flow": token, "Content-Type": "application/json"})
    with opener.open(req, timeout=3) as response:
        result = json.load(response)
    assert result["appkit_ready"] and result["running_bundle_id"] == "media.semenov.homeflow"
    return result

source = r"""
#import <AppKit/AppKit.h>
#include <stdio.h>
int main(void) {
    @autoreleasepool {
        NSRunningApplication *app = NSWorkspace.sharedWorkspace.frontmostApplication;
        if (!app || app.terminated || !app.bundleIdentifier) return 1;
        printf("%d %s\n", app.processIdentifier, app.bundleIdentifier.UTF8String);
    }
    return 0;
}
"""

with tempfile.TemporaryDirectory(prefix="hf-foreground-") as directory:
    path = pathlib.Path(directory)
    (path / "probe.m").write_text(source)
    subprocess.run(["/usr/bin/clang", "-framework", "AppKit", str(path / "probe.m"),
                    "-o", str(path / "probe")], check=True, timeout=30)
    owner = state()["pid"]
    # Hosted macOS images do not always have Google Chrome registered.
    # The AppKit regression is browser-independent; mandatory transitions
    # use the OS applications. Test Chrome additionally when installed.
    chrome = pathlib.Path("/Applications/Google Chrome.app")
    routes = [
        [("com.apple.TextEdit", "/System/Applications/TextEdit.app"),
         ("com.apple.finder", "/System/Library/CoreServices/Finder.app"),
         ("com.apple.TextEdit", "/System/Applications/TextEdit.app")],
    ]
    # A registered app bundle is not proof that LaunchServices can launch it.
    # Only the optional Chrome route may be skipped on hosted CI, and only
    # for the observed launch failure. Locally Chrome remains mandatory.
    hosted = os.environ.get("GITHUB_ACTIONS") == "true"
    if chrome.is_dir():
        launch = subprocess.run(["/usr/bin/open", "-a", str(chrome)],
                                capture_output=True, text=True, timeout=12)
        if launch.returncode == 0:
            routes.append([("com.google.Chrome", str(chrome)),
                           ("com.apple.finder", "/System/Library/CoreServices/Finder.app"),
                           ("com.google.Chrome", str(chrome))])
        elif hosted and "-10673" in launch.stderr:
            print("NOT TESTED: Chrome foreground transitions; hosted LaunchServices error -10673")
        else:
            raise RuntimeError("Chrome launch failed: " + launch.stderr.strip())
    elif hosted:
        print("NOT TESTED: Chrome foreground transitions; Chrome not installed in CI")
    else:
        raise AssertionError("Chrome not installed at the expected application path")
    for route in routes:
        seen = []
        for bundle, app_path in route:
            subprocess.run(["/usr/bin/open", "-a", app_path], check=True, timeout=12)
            deadline = time.monotonic() + 15
            actual = None
            reported = None
            while time.monotonic() < deadline:
                try:
                    line = subprocess.check_output([str(path / "probe")], text=True, timeout=3)
                    actual, active = line.strip().split(maxsplit=1)
                    result = state()
                    reported = result["frontmost_pid"]
                    assert result["pid"] == owner, "Home Flow process unexpectedly changed"
                    if active == bundle and reported == int(actual):
                        seen.append(reported)
                        break
                except (OSError, ValueError, AttributeError, KeyError, subprocess.SubprocessError):
                    pass
                time.sleep(.2)
            else:
                raise AssertionError(f"Foreground transition not confirmed: {bundle}; reference={actual}; host={reported}")
        assert seen[0] == seen[2] and seen[0] != seen[1], seen
        print("PASS: actual foreground transitions observed by same AppKit host:", " -> ".join(bundle for bundle, _ in route))
