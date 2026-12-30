#!/usr/bin/env bash
# Offline test, no Android build. Each host binary includes the 368 cancel fix.
set -euo pipefail
cd core
patch="$GITHUB_WORKSPACE/candidate/obhodus-system1111/core.patch"
scratch="$RUNNER_TEMP/rtc-host"
mkdir -p "$scratch"
export CARGO_INCREMENTAL=0
rustc +1.96.0 --edition 2021 -O "$GITHUB_WORKSPACE/candidate/obhodus-system1111/udp_cost.rs" -o "$scratch/udp-cost"
"$scratch/udp-cost"
cargo +1.96.0 test --locked -p olc-client --lib udp::tests -- --test-threads=1
cargo +1.96.0 test --locked -p olc-mtslink --lib a_failed_rejoin_takes_its_conference_back_and_a_good_one_does_not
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
  if ! bash "olc/interop/$carrier.sh" "$scratch/$which" gate >"$log" 2>&1; then
    status=1
    grep -Ei 'compil(e|ation)|time(d|out)|assertion|not found|build failed|error:|failed to|no tests|test.*(failed|panicked)' "$log" | grep -Eiv 'secret|token|key|auth|room|http|cookie|credential' | sed -E 's/[A-Za-z0-9._-]{30,}/[redacted]/g' | head -10 | cut -c1-150 || true
  fi
  grep -E 'cell .*map\[|--- (PASS|FAIL): TestGate|client memory|video packets forwarded|log lines, [0-9]+ with a secret' "$log" | cut -d'"' -f1 | cut -c1-600 || true
done
exit "$status"
