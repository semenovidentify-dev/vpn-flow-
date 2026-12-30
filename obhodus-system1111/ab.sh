#!/usr/bin/env bash
# Run only after native verification. Each host binary includes the 368 cancel fix.
set -euo pipefail
cd upstream/out/core/src
patch="$GITHUB_WORKSPACE/candidate/obhodus-system1111/core.patch"
scratch="$RUNNER_TEMP/rtc-host"
mkdir -p "$scratch"
export CARGO_PROFILE_RELEASE_STRIP=false CARGO_INCREMENTAL=0
build_host() {
  cargo +1.96.0 build --locked --release -p olc-client --features shaped-tls
  cp target/release/olc-client "$scratch/$1"
}
build_host after
git apply -R "$patch"
build_host before
git apply "$patch"
git diff --check
status=0
for item in mtslink:before mtslink:after ktalk:after ktalk:before; do
  carrier=${item%:*}
  which=${item#*:}
  echo "Loopback $carrier $which"
  log="$scratch/$carrier-$which.txt"
  # Print only synthetic aggregate metrics. No raw session or room logs.
  if ! bash "olc/interop/$carrier.sh" "$scratch/$which" gate >"$log" 2>&1; then status=1; fi
  grep -E 'cell .*map\[|--- (PASS|FAIL): TestGate|client memory|video packets forwarded|log lines, [0-9]+ with a secret' "$log" | cut -d'"' -f1 | cut -c1-600 || true
done
exit "$status"
