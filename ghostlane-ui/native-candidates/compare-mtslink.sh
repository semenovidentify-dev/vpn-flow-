#!/usr/bin/env bash
# Run in a fresh pinned checkout of xray-rust. Keep the two host builds incremental.
set -euo pipefail
patches="$(cd "$(dirname "$0")" && pwd)"
test "$(git rev-parse HEAD)" = b51b37cbe3cb19332cae0e3a7e1c57b81fa19546
for patch in vp8-network-stability vp8-mtslink-stability; do
    git diff --quiet
    git apply "$patches/$patch.patch"
    git apply "$patches/mtslink-mixed-regression.patch"
    (
        unset VPNFLOW_COMPARE_V33
        if [[ "$patch" == vp8-network-stability ]]; then export VPNFLOW_COMPARE_V33=1; fi
        cargo +1.96.0 test --locked -p olc-mtslink --lib vpnflow_mixed_admission -- --nocapture
    )
    git apply -R "$patches/mtslink-mixed-regression.patch"
    git apply -R "$patches/$patch.patch"
done
