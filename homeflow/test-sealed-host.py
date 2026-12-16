"""Verify a self-contained, public-only host on a disposable macOS runner."""
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
import tempfile

assert os.environ.get("GITHUB_ACTIONS") == "true"
assert sys.platform == "darwin"
temp = Path(os.environ["RUNNER_TEMP"])
out = temp/"HomeFlow-ARM64-check"
binary = out/"HomeFlow-verify"
if not binary.is_file():
    out = temp/"HomeFlow-native-check"
    binary = out/"HomeFlow-native"

def run(*args):
    subprocess.run(args, check=True)

assert subprocess.check_output(["lipo","-archs",binary], text=True).strip() == "arm64"
with tempfile.TemporaryDirectory(dir=temp) as work:
    src = Path(work)/"Home Flow.app"
    contents = src/"Contents"
    resources = contents/"Resources"
    resources.mkdir(parents=True)
    (contents/"MacOS").mkdir()
    shutil.copy2(binary, contents/"MacOS/HomeFlow")
    info = plistlib.loads(Path("Info.plist").read_bytes())
    info.update(CFBundleVersion="24.1.10",HomeFlowBuildID="24.1-audit.10")
    (contents/"Info.plist").write_bytes(plistlib.dumps(info))
    run(sys.executable,"make_icon.py",resources/"HomeFlow.icns")
    run("codesign","--force","--sign","-","--timestamp=none",src)
    def verify(app):
        run("codesign","--verify","--deep","--strict",'-R=identifier "media.semenov.homeflow"',app)
    verify(src)
    archive = out/"HomeFlow-sealed-host.zip"
    run("ditto","-c","-k","--norsrc","--keepParent",src,archive)
    extracted = Path(work)/"check"
    run("ditto","-x","-k",archive,extracted)
    verify(extracted/"Home Flow.app")
    print("PASS signed ARM64 bundle and ZIP roundtrip")
