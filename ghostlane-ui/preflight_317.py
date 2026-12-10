#!/usr/bin/env python3
"""317 narrowly scoped app candidate, applied after successful 316 preflight."""
import ast
import hashlib
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET
if sys.flags.optimize:
    raise SystemExit("317 requires assertions")
base = Path(__file__).resolve().parent
step = "pixel3608/prepare_single_pass_upstream.py"
allowed = {"sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt", "sharedUI/src/commonMain/kotlin/org/olcbox/app/vpn/UpstreamNetworkSelector.kt", "sharedUI/src/commonTest/kotlin/org/olcbox/app/vpn/UpstreamNetworkSelectorTest.kt"}
names = ("pixel3608SinglePassMatchesReference", "pixel3608NullExclusionAndZeroScore")
entries = [(name, hashlib.sha256((base/name).read_bytes()).hexdigest())
           for name in (Path(__file__).name, step)]
digest = hashlib.sha256("".join(name+"\0"+sha+"\n" for name,sha in entries).encode()).hexdigest()
if sys.argv[1:] == ["--manifest-app"]:
    print("OBHODUS_317_MANIFEST app", digest)
    for name, sha in entries:
        print(sha, name)
    raise SystemExit(0)
if len(sys.argv) == 3 and sys.argv[1] == "verify-tests":
    passed = set()
    for report in Path(sys.argv[2]).glob("TEST-*.xml"):
        for case in ET.parse(report).iter("testcase"):
            name = case.get("name", "").split("(")[0].split("[")[0]
            if name in names:
                assert all(case.find(tag) is None for tag in ("failure","error","skipped")), case.attrib
                passed.add(name)
    assert set(names) <= passed, sorted(set(names)-passed)
    print("OBHODUS_317_KOTLIN_TESTS PASS")
    raise SystemExit(0)
assert len(sys.argv) == 3 and sys.argv[1] == "app"
root = Path(sys.argv[2]).resolve()
def snap():
    names = subprocess.check_output(["git","-C",str(root),"ls-files","-z","--cached","--others","--exclude-standard"]).decode().split("\0")
    return {name: hashlib.sha256((root/name).read_bytes()).digest()
            for name in set(names) if name and (root/name).is_file()}
before = snap()
ast.parse((base/step).read_text(), filename=step)
subprocess.run([sys.executable,str(base/step),str(root)],check=True)
after = snap()
changed = {p for p in before.keys() | after.keys() if before.get(p) != after.get(p)}
assert changed == allowed, (sorted(changed-allowed), sorted(allowed-changed))
source = (root / "sharedUI/src/commonTest/kotlin/org/olcbox/app/vpn/UpstreamNetworkSelectorTest.kt").read_text()
assert all(source.count("fun "+name+"(") == 1 for name in names)
subprocess.run(["git","-C",str(root),"diff","--check"],check=True)
print("OBHODUS_317_SOURCE_PREFLIGHT app PASS",digest)
