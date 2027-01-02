#!/bin/bash
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" == true && "${RUNNER_ENVIRONMENT:-}" == github-hosted ]] || exit 2
cd "$(dirname "$0")/.."
APP="$RUNNER_TEMP/Applications/IslandFlow.app/Contents/MacOS/IslandFlow"
test -x "$APP"
# Only a uniquely named dummy notification from this isolated hosted runner.
# No TCC writes, no scanning history, no user data in output.
(
 sleep 3
 osascript -e 'display notification "Island Flow CI verification 037" with title "Island Flow test fixture"' || true
) &
"$APP" --banner-fixture-ci | tee telemetry-evidence/banner-probe.txt
wait
