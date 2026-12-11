#!/usr/bin/env python3
"""319 app gate. Apply after complete 317 app tree; never dispatch CI."""
import argparse
import hashlib
from pathlib import Path
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

BASE = Path(__file__).resolve().parent
STEP = BASE / 'pixel3613/prepare_beta_diagnostic_snapshot.py'
MANAGER = 'sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/AndroidVpnManager.kt'
HELPER = 'sharedUI/src/commonMain/kotlin/org/olcbox/app/log/BetaDiagnosticSnapshot.kt'
TEST = 'sharedUI/src/commonTest/kotlin/org/olcbox/app/log/BetaDiagnosticSnapshotTest.kt'
METHODS = ('exactBuildAndBattery', 'missingValuesNotZero', 'rejectsInjectedMetadata',
           'negativeTemperatureAndLargeScale', 'metadataSurvivesScrubbedExport', 'connectionLinksNeverReachExport')
CLASS = 'org.olcbox.app.log.BetaDiagnosticSnapshotTest'
NAME = re.compile(r'([A-Za-z_][A-Za-z0-9_]*)(?:\(\))?(?:\[jvm\])?')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify_reports(root):
    passed = set()
    for report in sorted(root.glob('TEST-*.xml')):
        for case in ET.parse(report).iter('testcase'):
            match = NAME.fullmatch(case.get('name', ''))
            if case.get('classname') != CLASS or not match or match[1] not in METHODS:
                continue
            method = match[1]
            require(method not in passed, 'Duplicate required test: ' + method)
            require(all(case.find(tag) is None for tag in ('failure', 'error', 'skipped')),
                    'Required test did not pass: ' + method)
            passed.add(method)
    require(passed == set(METHODS), 'Missing tests: ' + str(sorted(set(METHODS) - passed)))


def snapshot(root):
    names = subprocess.check_output(['git', '-C', str(root), 'ls-files', '-z', '--cached', '--others', '--exclude-standard']).decode().split('\0')
    return {name: hashlib.sha256((root / name).read_bytes()).digest()
            for name in set(names) if name and (root / name).is_file()}


def manifest():
    names = (Path(__file__).name, 'pixel3613/prepare_beta_diagnostic_snapshot.py',
             'pixel3613/BetaDiagnosticSnapshot.kt', 'pixel3613/BetaDiagnosticSnapshotTest.kt',
             'pixel3613/BetaDiagnosticSnapshotGradleTest.kt')
    identity = ''.join(name + '\0' + hashlib.sha256((BASE / name).read_bytes()).hexdigest() + '\n' for name in names)
    return hashlib.sha256(identity.encode()).hexdigest()


def apply(root):
    selector = root / 'sharedUI/src/commonMain/kotlin/org/olcbox/app/vpn/UpstreamNetworkSelector.kt'
    require('fun selectBest(' in selector.read_text() or 'fun <' in selector.read_text() and 'selectBest(' in selector.read_text(), 'Missing 317 selector')
    require(not (root / TEST).exists() and not (root / HELPER).exists(), '319 already applied')
    before = snapshot(root)
    subprocess.run([sys.executable, str(STEP), str(root)], check=True)
    (root / TEST).write_text((STEP.parent / 'BetaDiagnosticSnapshotGradleTest.kt').read_text())
    after = snapshot(root)
    changed = {p for p in before.keys() | after.keys() if before.get(p) != after.get(p)}
    require(changed == {MANAGER, HELPER, TEST, 'sharedUI/src/commonMain/kotlin/org/olcbox/app/log/LogScrubber.kt'}, 'Unexpected changed paths: ' + str(sorted(changed)))
    source = (root / TEST).read_text()
    require(all(source.count('@Test fun ' + method + '(') == 1 for method in METHODS), 'Missing Gradle tests')
    subprocess.run(['git', '-C', str(root), 'diff', '--check', 'HEAD'], check=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode', choices=('manifest', 'app', 'verify-tests'))
    p.add_argument('tree', type=Path, nargs='?')
    a = p.parse_args()
    require(not sys.flags.optimize, 'Assertions required')
    require((a.mode == 'manifest') == (a.tree is None), 'Provide tree except for manifest')
    if a.mode == 'verify-tests':
        verify_reports(a.tree)
        print('OBHODUS_319_DIAGNOSTIC_TESTS PASS', len(METHODS))
    else:
        if a.mode == 'app':
            apply(a.tree.resolve())
        print('OBHODUS_319_APP_MANIFEST', manifest())


if __name__ == '__main__':
    main()
