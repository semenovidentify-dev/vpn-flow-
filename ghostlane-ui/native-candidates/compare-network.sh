#!/usr/bin/env bash
# Run in a fresh pinned checkout. Do not run against a developer's working tree.
set -euo pipefail
export CARGO_TERM_COLOR=never
patches="$(cd "$(dirname "$0")" && pwd)"
pin=b51b37cbe3cb19332cae0e3a7e1c57b81fa19546
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
git -C "$work" init -q
git -C "$work" fetch -q --depth=1 https://github.com/ghostlane-project/xray-rust.git "$pin"
cd "$work"
git checkout -q --detach FETCH_HEAD
test "$(git rev-parse HEAD)" = "$pin"
rustup toolchain install 1.96.0 --profile minimal
for item in stock vp8-queue-optimized vp8-network-stability; do
    echo "=== $item ==="
    git restore --source=HEAD -- olc/olc-vp8channel/src
    if [[ "$item" != stock ]]; then git apply "$patches/$item.patch"; fi
    cp "$patches/vp8-network-regression.rs" olc/olc-vp8channel/tests/vpnflow_network.rs
    if [[ "${1:-}" = --burst-only ]]; then
        if [[ "$item" != stock ]]; then export VPNFLOW_EXPECT_FIFO=1; fi
        cargo +1.96.0 test --release --locked -p olc-vp8channel --test vpnflow_network same_peer_burst -- --ignored --nocapture
        continue
    fi
    cp "$patches/vp8-batch-bench.rs" olc/olc-vp8channel/tests/vpnflow_bench.rs
    cargo +1.96.0 test --release --locked -p olc-vp8channel --test vpnflow_network -- --nocapture --test-threads=1 > testcase.log 2>&1 && status=0 || status=$?
    cat testcase.log
    if [[ "$item" = vp8-network-stability ]]; then
        test "$status" = 0
        grep -F '3 passed; 0 failed' testcase.log
    else
        test "$status" = 101
        grep -F 'stale epoch reached the carrier' testcase.log
        grep -F 'oversize sample: 61446' testcase.log
        grep -F '1 passed; 2 failed' testcase.log
    fi
    cargo +1.96.0 test --release --locked -p olc-vp8channel --test vpnflow_bench -- --ignored --nocapture
done
