#!/usr/bin/env python3
"""Stage 324 workflow from 323; no dispatch, no request update.
Use on a disposable checkout only after 323 CI succeeds and owner approves.
Restore opt-in builder from cc6233affdead8924ae78f8a27f9d79779eccfa2 first.
"""
from pathlib import Path
import sys
import difflib

PAIRS = [
  [
    "      VPNFLOW_PIXEL_CORE_BATCH_318: \"1\"",
    "      VPNFLOW_PIXEL_CORE_BATCH_318: \"1\"\n      VPNFLOW_PIXEL_CORE_BATCH_324: \"1\""
  ],
  [
    "grep -Fx 'native_batch=318'",
    "grep -Fx 'native_batch=324'"
  ],
  [
    "grep -Fx 'version_name=35.6.323'",
    "grep -Fx 'version_name=35.6.324'"
  ],
  [
    "          python3 ghostlane-ui/pixel3617/prepare_compact_journal.py --self-test",
    "          python3 ghostlane-ui/pixel3617/prepare_compact_journal.py --self-test\n          python3 ghostlane-ui/pixel3618/prepare_ice_tcp_compaction_lab.py --self-test\n          python3 ghostlane-ui/pixel3618/model_ice_tcp_compaction.py"
  ],
  [
    "              echo \"VPNFLOW_318_NATIVE_MANIFEST=$beta318\" >> \"$GITHUB_ENV\"",
    "              echo \"VPNFLOW_318_NATIVE_MANIFEST=$beta318\" >> \"$GITHUB_ENV\"\n              beta324=\"$(python3 ghostlane-ui/preflight_324_native.py --manifest | tee 324-native-manifest.txt | awk '$1==\"OBHODUS_324_NATIVE_MANIFEST\" {print $2}')\"\n              [[ \"$beta324\" =~ ^[0-9a-f]{64}$ ]]\n              echo \"VPNFLOW_324_NATIVE_MANIFEST=$beta324\" >> \"$GITHUB_ENV\""
  ],
  [
    "\"$beta315\" \"$beta318\" | sha256sum",
    "\"$beta315\" \"$beta318\" \"$beta324\" | sha256sum"
  ],
  [
    "                 ! grep -Fxq 'VPNFLOW_PIXEL_CORE_BATCH_318_TESTS PASS' \"$out/report.txt\"; then",
    "                 ! grep -Fxq 'VPNFLOW_PIXEL_CORE_BATCH_318_TESTS PASS' \"$out/report.txt\" ||\n                 ! grep -Fxq \"VPNFLOW_PIXEL_CORE_BATCH_324_SHA256 $VPNFLOW_324_NATIVE_MANIFEST\" \"$out/report.txt\" ||\n                 ! grep -Fxq 'VPNFLOW_PIXEL_CORE_BATCH_324_TESTS PASS' \"$out/report.txt\"; then"
  ],
  [
    "            grep -Fx \"VPNFLOW_PIXEL_CORE_BATCH_318_TESTS PASS\" out/core/report.txt",
    "            grep -Fx \"VPNFLOW_PIXEL_CORE_BATCH_318_TESTS PASS\" out/core/report.txt\n            grep -Fx \"VPNFLOW_PIXEL_CORE_BATCH_324_SHA256 $VPNFLOW_324_NATIVE_MANIFEST\" out/core/report.txt\n            grep -Fx \"VPNFLOW_PIXEL_CORE_BATCH_324_TESTS PASS\" out/core/report.txt"
  ],
  [
    "../323-app-manifest.txt ../dist/",
    "../323-app-manifest.txt ../324-native-manifest.txt ../dist/"
  ]
]

def prepare(source):
    for old, new in PAIRS:
        if source.count(old) != 1:
            raise ValueError("unexpected workflow anchor: " + old[:100])
        source = source.replace(old, new, 1)
    for expected in ("grep -Fx 'app_batch=323'",
                     "prepare_compact_journal.py --verify-tests",
                     "release_temporary=true",
                     "VPNFLOW_PIXEL_CORE_BATCH_324_TESTS PASS"):
        assert expected in source, expected
    return source

if __name__ == "__main__":
    if sys.flags.optimize:
        raise SystemExit("assertions required")
    if len(sys.argv) != 2:
        raise SystemExit("expected path to 323 workflow; prints diff only")
    path = Path(sys.argv[1])
    before = path.read_text()
    after = prepare(before)
    print("".join(difflib.unified_diff(before.splitlines(True), after.splitlines(True),
          fromfile=str(path), tofile=str(path) + ".324")), end="")
