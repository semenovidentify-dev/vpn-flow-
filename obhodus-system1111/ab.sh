#!/usr/bin/env bash
# Offline test, no Android build. Each host binary includes the 368 cancel fix.
set -euo pipefail
cd core
patch="$GITHUB_WORKSPACE/candidate/obhodus-system1111/core.patch"
scratch="$RUNNER_TEMP/rtc-host"
mkdir -p "$scratch"
export CARGO_INCREMENTAL=0
if [ "$1" = prepare ]; then
rustc +1.96.0 --edition 2021 -O "$GITHUB_WORKSPACE/candidate/obhodus-system1111/udp_cost.rs" -o "$scratch/udp-cost"
"$scratch/udp-cost"
cargo +1.96.0 test --locked -p olc-client --lib udp::tests -- --test-threads=1
cargo +1.96.0 test --locked -p olc-mtslink --lib a_failed_rejoin_takes_its_conference_back_and_a_good_one_does_not
build_host() {
  cargo +1.96.0 build --locked --release -p olc-client --features shaped-tls
  cp target/release/olc-client "$scratch/$1"
}
race="$GITHUB_WORKSPACE/candidate/obhodus-system1111/udp_race.py"
check_size() {
  cargo +1.96.0 test --locked -p olc-client --lib socks::tests::per_connection_futures -- --nocapture
}
check_size
python3 "$race" after
build_host after
git apply -R "$patch"
check_size
python3 "$race" before
build_host before
git apply "$patch"
git diff --check
exit 0
fi
status=0
carrier="$1"
which="$2"
case "$carrier:$which" in
  mtslink:before|mtslink:after|ktalk:before|ktalk:after) ;;
  *) exit 2 ;;
esac
echo "Loopback $carrier $which"
  log="$scratch/$carrier-$which.txt"
  # Print only synthetic aggregate metrics. No raw session or room logs.
  if ! bash "olc/interop/$carrier.sh" "$scratch/$which" gate >"$log" 2>&1; then
    status=1
    grep -Ei 'compil(e|ation)|time(d|out)|assertion|not found|build failed|error:|failed to|no tests|test.*(failed|panicked)' "$log" | grep -Eiv 'secret|token|key|auth|room|http|cookie|credential' | sed -E 's/[A-Za-z0-9._-]{30,}/[redacted]/g' | head -10 | cut -c1-150 || true
  fi
  grep -E 'cell .*map\[|--- (PASS|FAIL): TestGate|client memory|video packets forwarded|log lines, [0-9]+ with a secret' "$log" | cut -d'"' -f1 | cut -c1-600 || true
  if [ "$carrier" = ktalk ]; then expected=8; else expected=6; fi
  actual=$(grep -c 'cell .*map\[' "$log" || true)
  echo "gate_cells=$actual expected=$expected status=$status"
  if [ "$status" -ne 0 ]; then
    grep -Ei '([0-9]+ (leaks|timeouts|unexpected)|threshold|fatal[: ]|gate: |unreported|did not run|got [0-9]+.*want)' "$log" | grep -Eiv 'secret|token|key|auth|room|http|cookie|credential' | sed -E 's/[A-Za-z0-9._-]{30,}/[redacted]/g' | head -8 | cut -c1-155 || true
  fi
  exit "$status"
