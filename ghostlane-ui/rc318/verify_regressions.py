#!/usr/bin/env python3
"""Verify mandatory JVM regression identities in a single Gradle report directory."""
import argparse
import re
import xml.etree.ElementTree as ET
from pathlib import Path

TRACKER = 'org.olcbox.app.vpn.service.TunStallTrackerTest'
SELECTOR = 'org.olcbox.app.vpn.UpstreamNetworkSelectorTest'
REQUIRED = {
    (TRACKER, 'pixel3595SmallSamplesBreakStreakAndDoNotProbe'),
    (TRACKER, 'pixel3595FailedLivenessBreaksStreak'),
    (TRACKER, 'pixel3595MissingReadDiscardsBaselineAndStreak'),
    (SELECTOR, 'pixel3597LostNetworkNeverWinsFallbackSelection'),
    (SELECTOR, 'pixel3597FallbackRetainsOriginalPriorityAndTieOrder'),
    (SELECTOR, 'pixel3608SinglePassMatchesReference'),
    (SELECTOR, 'pixel3608NullExclusionAndZeroScore'),
}
METHOD = re.compile(r'([A-Za-z_][A-Za-z0-9_]*)(?:\(\))?(?:\[jvm\])?')


def verify_reports(directory: Path):
    reports = sorted(directory.glob('TEST-*.xml'))
    if not reports:
        raise ValueError('No JVM test reports')
    passed = set()
    for report in reports:
        root = ET.parse(report).getroot()
        for case in root.iter('testcase'):
            match = METHOD.fullmatch(case.get('name', ''))
            if not match:
                continue
            identity = (case.get('classname', ''), match[1])
            if identity not in REQUIRED:
                continue
            if identity in passed:
                raise ValueError(f'Duplicate required test: {identity}')
            if any(case.find(tag) is not None for tag in ('failure', 'error', 'skipped')):
                raise ValueError(f'Required test did not pass: {identity}')
            passed.add(identity)
    if REQUIRED != passed:
        raise ValueError(f'Missing required tests: {sorted(REQUIRED - passed)}')
    return passed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report_dir', type=Path)
    args = parser.parse_args()
    passed = verify_reports(args.report_dir)
    print(f'OBHODUS_318_REGRESSION_IDENTITIES PASS {len(passed)}')


if __name__ == '__main__':
    main()
