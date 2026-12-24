#!/usr/bin/env python3
"""Prepare the pinned upstream Android builder for one explicitly approved patch.

The source pin, release flags and ABI checks remain upstream's. This script
does not apply the native patch until the builder has verified the core pin.
"""
from pathlib import Path
import hashlib
import os
import sys

p = Path(sys.argv[1]) / "scripts/build-ghostlane-core-android.sh"
s = p.read_text()

def replace(old, new):
    global s
    if s.count(old) != 1:
        raise SystemExit("Unexpected pinned builder anchor: " + old[:80])
    s = s.replace(old, new, 1)

replace('kept() {\n', '''# The candidate is a separate build identity, never a stock-core cache hit.
: "${VPNFLOW_NATIVE_PATCH:?missing approved candidate patch}"
patch_sha="$(sha256sum "$VPNFLOW_NATIVE_PATCH" | cut -d ' ' -f 1)"
stamp="$stamp vpnflow-patch $patch_sha"
kept() {
''')
replace('test "$(git -C "$src" rev-parse HEAD)" = "$GHOSTLANE_CORE_COMMIT"\n',
'''test "$(git -C "$src" rev-parse HEAD)" = "$GHOSTLANE_CORE_COMMIT"
test "$GHOSTLANE_CORE_COMMIT" = "3c1e17bc4ce02035db23ed578fc81af73b8adbfb"
git -C "$src" diff --quiet
git -C "$src" apply --check "$VPNFLOW_NATIVE_PATCH"
git -C "$src" apply "$VPNFLOW_NATIVE_PATCH"
case "$(basename "$VPNFLOW_NATIVE_PATCH")" in
    vp8-mtslink-stability.patch)
        expected_native_files="$(printf '%s\\n' olc/olc-mtslink/src/session.rs olc/olc-vp8channel/src/channel.rs olc/olc-vp8channel/src/vp9.rs olc/olc-vp8channel/src/wire.rs olc/olc-vp8channel/src/writer.rs)"
        ;;
    vp8-queue-optimized.patch|vp8-network-stability.patch)
        expected_native_files="$(printf '%s\\n' olc/olc-vp8channel/src/channel.rs olc/olc-vp8channel/src/wire.rs olc/olc-vp8channel/src/writer.rs)"
        ;;
    vp8-single-datagram.patch|vp8-two-datagram.patch|vp8-pending-order.patch)
        expected_native_files="olc/olc-vp8channel/src/writer.rs"
        ;;
    *) echo "Unsupported native patch identity" >&2; exit 1 ;;
esac
test "$(git -C "$src" diff --name-only)" = "$expected_native_files"
git -C "$src" diff --check
''')
replace('say "PIN $GHOSTLANE_CORE_COMMIT ($profile, Rust $GHOSTLANE_CORE_TOOLCHAIN, NDK $ANDROID_NDK_VERSION, API $api, features: boring)"\n',
'''say "PIN $GHOSTLANE_CORE_COMMIT ($profile, Rust $GHOSTLANE_CORE_TOOLCHAIN, NDK $ANDROID_NDK_VERSION, API $api, features: boring)"
say "VPNFLOW_PATCH_SHA256 $patch_sha"
(cd "$src" && $cargo_ test --locked -p olc-ktalk -p olc-dion --lib) 2>&1 | tee -a "$cargo_log"
(cd "$src" && $cargo_ test --locked -p olc-ffi --lib set_provider_takes_) 2>&1 | tee -a "$cargo_log"
grep -F "set_provider_takes_ktalk ... ok" "$cargo_log"
grep -F "set_provider_takes_dion ... ok" "$cargo_log"
say "OBHODUS_338_CARRIERS PASS"
# Fail closed: the candidate cannot be compiled for Android if its crate tests fail.
(cd "$src" && $cargo_ test --locked -p olc-vp8channel) 2>&1 | tee -a "$cargo_log"
say "VPNFLOW_VP8_TESTS PASS"
''')
# Include the fixture digest in the generated builder identity (and cache stamp).
fixture = Path(__file__).parent / "native-candidates/mtslink-mixed-regression.patch"
digest = hashlib.sha256(fixture.read_bytes()).hexdigest()
replace('say "VPNFLOW_VP8_TESTS PASS"\n', '''say "VPNFLOW_VP8_TESTS PASS"
if [[ "$(basename "$VPNFLOW_NATIVE_PATCH")" == vp8-mtslink-stability.patch ]]; then
    fixture="$(dirname "$VPNFLOW_NATIVE_PATCH")/mtslink-mixed-regression.patch"
    test "$(sha256sum "$fixture" | cut -d ' ' -f 1)" = "FIXTURE_DIGEST"
    git -C "$src" apply "$fixture"
    (cd "$src" && $cargo_ test --locked -p olc-mtslink --lib vpnflow_mixed_admission -- --nocapture) 2>&1 | tee -a "$cargo_log"
    grep -Fx "test session::tests::vpnflow_mixed_admission ... ok" "$cargo_log"
    git -C "$src" apply -R "$fixture"
    say "VPNFLOW_MTSLINK_TEST PASS FIXTURE_DIGEST"
fi
'''.replace("FIXTURE_DIGEST", digest))
# Include the exact connection overlay in the builder hash used by its cache stamp.
if os.environ.get("VPNFLOW_CONNECTION_PATCH"):
    connection = Path(os.environ["VPNFLOW_CONNECTION_PATCH"])
    connection_sha = hashlib.sha256(connection.read_bytes()).hexdigest()
    replace('git -C "$src" diff --check\n', '''git -C "$src" diff --check
test "$(basename "$VPNFLOW_NATIVE_PATCH")" = vp8-mtslink-stability.patch
test "$(sha256sum "$VPNFLOW_CONNECTION_PATCH" | cut -d ' ' -f 1)" = "CONNECTION_DIGEST"
git -C "$src" apply --check "$VPNFLOW_CONNECTION_PATCH"
git -C "$src" apply "$VPNFLOW_CONNECTION_PATCH"
git -C "$src" diff --check
'''.replace("CONNECTION_DIGEST", connection_sha))
    replace('say "VPNFLOW_PATCH_SHA256 $patch_sha"\n', '''say "VPNFLOW_PATCH_SHA256 $patch_sha"
say "VPNFLOW_CONNECTION_SHA256 CONNECTION_DIGEST"
'''.replace("CONNECTION_DIGEST", connection_sha))
# Every overlay and test digest is part of the generated builder's cache identity.
if os.environ.get("VPNFLOW_PIXEL35") == "1":
    pixel = Path(__file__).parent / "pixel35"
    wake_patch = pixel.parent / "native-candidates/kcp-read-wake-lab.patch"
    idle_patch = pixel / "kcp-idle.patch"
    idle_test = pixel / "idle_timer_test.rs"
    for file in (wake_patch, idle_patch, idle_test):
        if not file.is_file():
            raise SystemExit(f"Missing V35 input {file.name}")
    digests = {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in (wake_patch, idle_patch, idle_test)}
    anchor = 'git -C "$src" apply "$VPNFLOW_CONNECTION_PATCH"\n'
    replace(anchor, anchor + '''candidate_dir="$(dirname "$VPNFLOW_NATIVE_PATCH")"
pixel_dir="$candidate_dir/../pixel35"
test "$(sha256sum "$candidate_dir/kcp-read-wake-lab.patch" | cut -d ' ' -f 1)" = "WAKE_SHA"
test "$(sha256sum "$pixel_dir/kcp-idle.patch" | cut -d ' ' -f 1)" = "IDLE_SHA"
test "$(sha256sum "$pixel_dir/idle_timer_test.rs" | cut -d ' ' -f 1)" = "TEST_SHA"
git -C "$src" apply "$candidate_dir/kcp-read-wake-lab.patch"
git -C "$src" apply "$pixel_dir/kcp-idle.patch"
cp "$pixel_dir/idle_timer_test.rs" "$src/olc/olc-vp8channel/tests/pixel35_idle.rs"
'''.replace("WAKE_SHA", digests[wake_patch.name]).replace("IDLE_SHA", digests[idle_patch.name]).replace("TEST_SHA", digests[idle_test.name]))
    replace('say "VPNFLOW_VP8_TESTS PASS"\n', '''say "VPNFLOW_VP8_TESTS PASS"
grep -Fx "test idle_timers_and_first_send ... ok" "$cargo_log"
(cd "$src" && $cargo_ test --locked -p olc-kcp) 2>&1 | tee -a "$cargo_log"
say "VPNFLOW_PIXEL35_SHA256 IDLE_SHA"
'''.replace("IDLE_SHA", digests[idle_patch.name]))
# V35.1: only the independently tested ACK retry overlay; exact digests
# participate in the builder stamp and the native report.
if os.environ.get("VPNFLOW_PIXEL351") == "1":
    if os.environ.get("VPNFLOW_PIXEL35") != "1":
        raise SystemExit("V35.1 requires the V35 stack")
    lab = Path(__file__).parent / "pixel351"
    ack = lab / "ack-retry.patch"
    fixture = lab / "ack-refusal-test.patch"
    ack_sha = hashlib.sha256(ack.read_bytes()).hexdigest()
    fixture_sha = hashlib.sha256(fixture.read_bytes()).hexdigest()
    replace('cp "$pixel_dir/idle_timer_test.rs" "$src/olc/olc-vp8channel/tests/pixel35_idle.rs"\n', '''cp "$pixel_dir/idle_timer_test.rs" "$src/olc/olc-vp8channel/tests/pixel35_idle.rs"
lab_dir="$candidate_dir/../pixel351"
test "$(sha256sum "$lab_dir/ack-retry.patch" | cut -d ' ' -f 1)" = "ACK_SHA"
test "$(sha256sum "$lab_dir/ack-refusal-test.patch" | cut -d ' ' -f 1)" = "FIXTURE_SHA"
git -C "$src" apply --unidiff-zero --check "$lab_dir/ack-retry.patch"
git -C "$src" apply --unidiff-zero "$lab_dir/ack-retry.patch"
git -C "$src" apply --unidiff-zero --check "$lab_dir/ack-refusal-test.patch"
git -C "$src" apply --unidiff-zero "$lab_dir/ack-refusal-test.patch"
git -C "$src" diff --check
'''.replace("ACK_SHA", ack_sha).replace("FIXTURE_SHA", fixture_sha))
    replace('say "VPNFLOW_VP8_TESTS PASS"\n', '''say "VPNFLOW_VP8_TESTS PASS"
grep -Fx "test lane::tests::pixel351_ack_refusal_retries_exact_sample ... ok" "$cargo_log"
grep -Fx "test lane::tests::pixel351_ack_retry_does_not_cross_reset ... ok" "$cargo_log"
say "VPNFLOW_PIXEL351_SHA256 ACK_SHA"
'''.replace("ACK_SHA", ack_sha))
# V35.2: independently tested pacing accounting overlay.
if os.environ.get("VPNFLOW_PIXEL352") == "1":
    if os.environ.get("VPNFLOW_PIXEL351") != "1":
        raise SystemExit("V35.2 requires the V35.1 stack")
    lab = Path(__file__).parent / "pixel352"
    patch = lab / "pacing-refusal.patch"
    fixture = lab / "pacing-refusal-test.patch"
    patch_sha = hashlib.sha256(patch.read_bytes()).hexdigest()
    fixture_sha = hashlib.sha256(fixture.read_bytes()).hexdigest()
    replace('git -C "$src" apply --unidiff-zero "$lab_dir/ack-refusal-test.patch"\n', '''git -C "$src" apply --unidiff-zero "$lab_dir/ack-refusal-test.patch"
pacing_dir="$candidate_dir/../pixel352"
test "$(sha256sum "$pacing_dir/pacing-refusal.patch" | cut -d ' ' -f 1)" = "PACING_SHA"
test "$(sha256sum "$pacing_dir/pacing-refusal-test.patch" | cut -d ' ' -f 1)" = "FIXTURE_SHA"
git -C "$src" apply --unidiff-zero --check "$pacing_dir/pacing-refusal.patch"
git -C "$src" apply --unidiff-zero "$pacing_dir/pacing-refusal.patch"
git -C "$src" apply --unidiff-zero --check "$pacing_dir/pacing-refusal-test.patch"
git -C "$src" apply --unidiff-zero "$pacing_dir/pacing-refusal-test.patch"
git -C "$src" diff --check
'''.replace("PACING_SHA", patch_sha).replace("FIXTURE_SHA", fixture_sha))
    replace('say "VPNFLOW_VP8_TESTS PASS"\n', '''say "VPNFLOW_VP8_TESTS PASS"
grep -Fx "test lane::tests::pixel352_refused_sample_does_not_spend_pacing_credit ... ok" "$cargo_log"
say "VPNFLOW_PIXEL352_SHA256 PACING_SHA"
'''.replace("PACING_SHA", patch_sha))
# V35.3: digest-bound, host-tested constrained VP9 idle-clock experiment.
if os.environ.get("VPNFLOW_PIXEL353") == "1":
    if os.environ.get("VPNFLOW_PIXEL352") != "1":
        raise SystemExit("V35.3 requires the V35.2 stack")
    clock = Path(__file__).parent / "pixel353/prepare_idle_clock.py"
    clock_sha = hashlib.sha256(clock.read_bytes()).hexdigest()
    replace('git -C "$src" apply --unidiff-zero "$pacing_dir/pacing-refusal-test.patch"\n', '''git -C "$src" apply --unidiff-zero "$pacing_dir/pacing-refusal-test.patch"
clock_file="$candidate_dir/../pixel353/prepare_idle_clock.py"
test "$(sha256sum "$clock_file" | cut -d ' ' -f 1)" = "CLOCK_SHA"
python3 "$clock_file" "$src"
git -C "$src" diff --check
'''.replace("CLOCK_SHA", clock_sha))
    replace('say "VPNFLOW_VP8_TESTS PASS"\n', '''say "VPNFLOW_VP8_TESTS PASS"
grep -Fx "test transport::wake_lab_tests::pixel353_idle_clock_preserves_carrier_and_wakes_datagram ... ok" "$cargo_log"
say "VPNFLOW_PIXEL353_SHA256 CLOCK_SHA"
'''.replace("CLOCK_SHA", clock_sha))
# V35.4: digest-bound UDP ingress admission, already host-tested.
if os.environ.get("VPNFLOW_PIXEL354") == "1":
    if os.environ.get("VPNFLOW_PIXEL353") != "1":
        raise SystemExit("V35.4 requires the V35.3 stack")
    udp = Path(__file__).parent / "pixel354/prepare_udp_admission.py"
    udp_sha = hashlib.sha256(udp.read_bytes()).hexdigest()
    replace('python3 "$clock_file" "$src"\n', '''python3 "$clock_file" "$src"
udp_file="$candidate_dir/../pixel354/prepare_udp_admission.py"
test "$(sha256sum "$udp_file" | cut -d ' ' -f 1)" = "UDP_SHA"
python3 "$udp_file" "$src"
git -C "$src" diff --check
'''.replace("UDP_SHA", udp_sha))
    replace('say "VPNFLOW_VP8_TESTS PASS"\n', '''say "VPNFLOW_VP8_TESTS PASS"
(cd "$src" && $cargo_ test --locked -p olc-rtc --lib) 2>&1 | tee -a "$cargo_log"
grep -F "pixel354_ingress_copies_only_admitted_datagrams ... ok" "$cargo_log"
say "VPNFLOW_PIXEL354_SHA256 UDP_SHA"
'''.replace("UDP_SHA", udp_sha))
# V35.5: tested deferred TCP buffer compaction.
if os.environ.get("VPNFLOW_PIXEL355") == "1":
    if os.environ.get("VPNFLOW_PIXEL354") != "1":
        raise SystemExit("V35.5 requires the V35.4 stack")
    tcp = Path(__file__).parent / "pixel355/prepare_tcp_buffer.py"
    tcp_sha = hashlib.sha256(tcp.read_bytes()).hexdigest()
    replace('python3 "$udp_file" "$src"\n', '''python3 "$udp_file" "$src"
tcp_file="$candidate_dir/../pixel355/prepare_tcp_buffer.py"
test "$(sha256sum "$tcp_file" | cut -d ' ' -f 1)" = "TCP_SHA"
python3 "$tcp_file" "$src"
git -C "$src" diff --check
'''.replace("TCP_SHA", tcp_sha))
    replace('grep -F "pixel354_ingress_copies_only_admitted_datagrams ... ok" "$cargo_log"\n', '''grep -F "pixel354_ingress_copies_only_admitted_datagrams ... ok" "$cargo_log"
grep -F "pixel355_short_writes_preserve_bytes_without_repeated_compaction ... ok" "$cargo_log"
grep -F "pixel355_partial_buffer_is_released_on_error_or_eof ... ok" "$cargo_log"
say "VPNFLOW_PIXEL355_SHA256 TCP_SHA"
'''.replace("TCP_SHA", tcp_sha))
# V35.6: tested TCP-only stalled writer deadline and lifecycle wakeups.
if os.environ.get("VPNFLOW_PIXEL356") == "1":
    if os.environ.get("VPNFLOW_PIXEL355") != "1":
        raise SystemExit("V35.6 requires the V35.5 stack")
    clock = Path(__file__).parent / "pixel356/prepare_tcp_stall_clock.py"
    stall_sha = hashlib.sha256(clock.read_bytes()).hexdigest()
    replace('python3 "$tcp_file" "$src"\n', '''python3 "$tcp_file" "$src"
stall_file="$candidate_dir/../pixel356/prepare_tcp_stall_clock.py"
test "$(sha256sum "$stall_file" | cut -d ' ' -f 1)" = "STALL_SHA"
python3 "$stall_file" "$src"
git -C "$src" diff --check
'''.replace("STALL_SHA", stall_sha))
    replace('grep -F "pixel355_partial_buffer_is_released_on_error_or_eof ... ok" "$cargo_log"\n', '''grep -F "pixel355_partial_buffer_is_released_on_error_or_eof ... ok" "$cargo_log"
grep -F "pixel356_stall_deadline_tracks_live_pending_connections ... ok" "$cargo_log"
grep -F "pixel356_stall_clock_preserves_timeout_close_and_diagnostic_deadlines ... ok" "$cargo_log"
say "VPNFLOW_PIXEL356_SHA256 STALL_SHA"
'''.replace("STALL_SHA", stall_sha))
# V35.8 isolated Android-only two-worker candidate. Fail closed on pin/fixture drift.
if os.environ.get("VPNFLOW_PIXEL358") == "1":
    if os.environ.get("VPNFLOW_PIXEL356") != "1":
        raise SystemExit("V35.8 requires the complete V35.6 stack")
    lab = Path(__file__).parent / "pixel358"
    runtime = lab / "prepare_android_runtime.py"
    matrix = lab / "runtime_matrix.rs"
    runtime_sha = hashlib.sha256(runtime.read_bytes()).hexdigest()
    matrix_sha = hashlib.sha256(matrix.read_bytes()).hexdigest()
    replace('python3 "$stall_file" "$src"\n', '''python3 "$stall_file" "$src"
runtime_file="$candidate_dir/../pixel358/prepare_android_runtime.py"
matrix_file="$candidate_dir/../pixel358/runtime_matrix.rs"
test "$(sha256sum "$runtime_file" | cut -d ' ' -f 1)" = "RUNTIME_SHA"
test "$(sha256sum "$matrix_file" | cut -d ' ' -f 1)" = "MATRIX_SHA"
python3 "$runtime_file" "$src"
mkdir -p "$src/crates/ghostlane-runtime/tests"
cp "$matrix_file" "$src/crates/ghostlane-runtime/tests/pixel358_runtime.rs"
git -C "$src" diff --check
'''.replace("RUNTIME_SHA", runtime_sha).replace("MATRIX_SHA", matrix_sha))
    replace('say "VPNFLOW_PIXEL356_SHA256 STALL_SHA"\n'.replace("STALL_SHA", stall_sha), '''say "VPNFLOW_PIXEL356_SHA256 STALL_SHA"
(cd "$src" && $cargo_ test --locked -p ghostlane-runtime --lib) 2>&1 | tee -a "$cargo_log"
for workers in 6 2 6 2 6 2; do
    (cd "$src" && VPNFLOW_WORKERS="$workers" $cargo_ test --locked --release -p ghostlane-runtime --test pixel358_runtime -- --nocapture) 2>&1 | tee -a "$cargo_log"
done
test "$(grep -c '^RUNTIME_MATRIX workers=2 ' "$cargo_log")" -eq 3
test "$(grep -c '^RUNTIME_MATRIX workers=6 ' "$cargo_log")" -eq 3
say "VPNFLOW_PIXEL358_SHA256 RUNTIME_SHA MATRIX_SHA"
say "VPNFLOW_PIXEL358_RUNTIME_TESTS PASS"
'''.replace("STALL_SHA", stall_sha).replace("RUNTIME_SHA", runtime_sha).replace("MATRIX_SHA", matrix_sha))
# V35.9: bypass copying for in-order VP9 packets, retain loss handling.
if os.environ.get("VPNFLOW_PIXEL359") == "1":
    if os.environ.get("VPNFLOW_PIXEL358") != "1":
        raise SystemExit("V35.9 requires the isolated V35.8 stack")
    reader = Path(__file__).parent / "pixel359/prepare_vp9_receive.py"
    reader_sha = hashlib.sha256(reader.read_bytes()).hexdigest()
    replace('python3 "$runtime_file" "$src"\n', '''python3 "$runtime_file" "$src"
reader_file="$candidate_dir/../pixel359/prepare_vp9_receive.py"
test "$(sha256sum "$reader_file" | cut -d ' ' -f 1)" = "READER_SHA"
python3 "$reader_file" "$src"
git -C "$src" diff --check
'''.replace("READER_SHA", reader_sha))
    replace('say "VPNFLOW_VP8_TESTS PASS"\n', '''say "VPNFLOW_VP8_TESTS PASS"
grep -F "pixel359_ordered_vp9_uses_no_reorder_payload_buffers ... ok" "$cargo_log"
grep -F "pixel359_vp9_matches_queued_reference_across_loss_and_wrap ... ok" "$cargo_log"
say "VPNFLOW_PIXEL359_SHA256 READER_SHA"
say "VPNFLOW_PIXEL359_TESTS PASS"
'''.replace("READER_SHA", reader_sha))
# V35.10: exact incremental MTS Link reader capacity accounting.
if os.environ.get("VPNFLOW_PIXEL3510") == "1":
    if os.environ.get("VPNFLOW_PIXEL359") != "1":
        raise SystemExit("V35.10 requires the V35.9 stack")
    accounting = Path(__file__).parent / "pixel3510/prepare_reader_accounting.py"
    accounting_sha = hashlib.sha256(accounting.read_bytes()).hexdigest()
    replace('python3 "$reader_file" "$src"\n', '''python3 "$reader_file" "$src"
accounting_file="$candidate_dir/../pixel3510/prepare_reader_accounting.py"
test "$(sha256sum "$accounting_file" | cut -d ' ' -f 1)" = "ACCOUNTING_SHA"
python3 "$accounting_file" "$src"
git -C "$src" diff --check
'''.replace("ACCOUNTING_SHA", accounting_sha))
    replace('say "VPNFLOW_PIXEL359_TESTS PASS"\n', '''say "VPNFLOW_PIXEL359_TESTS PASS"
(cd "$src" && $cargo_ test --locked -p olc-mtslink --lib readers::tests) 2>&1 | tee -a "$cargo_log"
grep -F "test readers::tests::pixel3510_held_gauge_matches_full_scan_after_every_packet ... ok" "$cargo_log"
grep -F "test readers::tests::the_tenth_track_replaces_the_one_fed_longest_ago ... ok" "$cargo_log"
grep -F "test readers::tests::an_oversize_payload_reaches_no_reader ... ok" "$cargo_log"
say "VPNFLOW_PIXEL3510_SHA256 ACCOUNTING_SHA"
say "VPNFLOW_PIXEL3510_TESTS PASS"
'''.replace("ACCOUNTING_SHA", accounting_sha))
# V35.11–V35.14: owner-approved aggregate native hot-path candidate.
if os.environ.get("VPNFLOW_PIXEL_CORE_BATCH") == "1":
    if os.environ.get("VPNFLOW_PIXEL3510") != "1":
        raise SystemExit("Pixel core batch requires the complete 304 stack")
    batch_files = [
        ("path_note", "pixel3511/prepare_driver_path_note.py"),
        ("copy_progress", "pixel3512/prepare_copy_progress.py"),
        ("pool_peaks", "pixel3513/prepare_pool_peaks.py"),
        ("ack_index", "pixel3514/prepare_kcp_ack_index.py"),
    ]
    install = []
    digests = []
    for name, relative in batch_files:
        digest = hashlib.sha256((Path(__file__).parent / relative).read_bytes()).hexdigest()
        digests.append(digest)
        install.extend([
            f'{name}_file="$candidate_dir/../{relative}"',
            f'test "$(sha256sum "${{{name}_file}}" | cut -d \' \' -f 1)" = "{digest}"',
            f'python3 "${{{name}_file}}" "$src"',
        ])
    replace('python3 "$accounting_file" "$src"\n',
            'python3 "$accounting_file" "$src"\n' + '\n'.join(install) + '\ngit -C "$src" diff --check\n')
    # Repeated insertion after VP8 PASS reverses the order of the blocks.
    # RTC and runtime suites precede KCP in the generated builder; attach
    # directly after the KCP command, not after the earlier runtime marker.
    replace('(cd "$src" && $cargo_ test --locked -p olc-kcp) 2>&1 | tee -a "$cargo_log"\n', '''(cd "$src" && $cargo_ test --locked -p olc-kcp) 2>&1 | tee -a "$cargo_log"
(cd "$src" && $cargo_ test --locked -p olc-client --lib copy::tests) 2>&1 | tee -a "$cargo_log"
grep -F "test copy::tests::pixel3512_progress_sum_matches_wrapping_atomic_total ... ok" "$cargo_log"
grep -F "test copy::tests::pixel3512_half_open_progress_preserves_grace_and_counts ... ok" "$cargo_log"
grep -F "test copy::tests::pixel3513_pool_peaks_remain_exact_under_concurrent_updates ... ok" "$cargo_log"
grep -F "test peer::tests::pixel3511_driver_path_note_preserves_diagnostics ... ok" "$cargo_log"
grep -F "test kcp::pixel3514_ack_index_tests::pixel3514_indexed_ack_matches_linear_across_wrap_and_una ... ok" "$cargo_log"
grep -F "test kcp::pixel3514_ack_index_tests::pixel3514_noncontiguous_queue_keeps_reference_fallback ... ok" "$cargo_log"
say "VPNFLOW_PIXEL_CORE_BATCH_SHA256 BATCH_DIGESTS"
say "VPNFLOW_PIXEL_CORE_BATCH_TESTS PASS"
'''.replace("BATCH_DIGESTS", " ".join(digests)))
# 35.6.306: selected hot-path overlays; 3515 and 3518 remain deferred.
if os.environ.get("VPNFLOW_PIXEL_CORE_BATCH_306") == "1":
    if os.environ.get("VPNFLOW_PIXEL_CORE_BATCH") != "1":
        raise SystemExit("306 requires the verified 305 stack")
    next_files = [
        ("kcp_recvbuf", "pixel3516/prepare_kcp_recvbuf.py"),
        ("kcp_message", "pixel3517/prepare_kcp_message_read.py"),
        ("udp_scratch", "pixel3519/prepare_udp_batch_scratch.py"),
        ("vp9_packetize", "pixel3520/prepare_vp9_packetize.py"),
        ("kcp_output_route", "pixel3521/prepare_kcp_output_route.py"),
        ("kcp_batch_recycle", "pixel3522/prepare_kcp_batch_recycle.py"),
    ]
    install_306 = []
    digests_306 = []
    for name, relative in next_files:
        digest = hashlib.sha256((Path(__file__).parent / relative).read_bytes()).hexdigest()
        digests_306.append(digest)
        install_306.extend([
            f'{name}_file="$candidate_dir/../{relative}"',
            f'test "$(sha256sum "${{{name}_file}}" | cut -d \' \' -f 1)" = "{digest}"',
            f'python3 "${{{name}_file}}" "$src"',
        ])
    replace('python3 "${ack_index_file}" "$src"\n',
            'python3 "${ack_index_file}" "$src"\n' + '\n'.join(install_306) + '\ngit -C "$src" diff --check\n')
    # All VP8/KCP/RTC/runtime/copy suites run before this marker.
    # Require the complete MTS Link lib suite too, not only the mixed/reader fixtures.
    replace('say "VPNFLOW_PIXEL_CORE_BATCH_TESTS PASS"\n', '''say "VPNFLOW_PIXEL_CORE_BATCH_TESTS PASS"
(cd "$src" && $cargo_ test --locked -p olc-mtslink --lib) 2>&1 | tee -a "$cargo_log"
grep -E '^test ([[:alnum:]_]+::)*pixel3516_short_reads_reuse_initialized_segment_buffer [.][.][.] ok$' "$cargo_log"
grep -E '^test ([[:alnum:]_]+::)*pixel3517_message_reader_handles_delayed_reordered_segments [.][.][.] ok$' "$cargo_log"
grep -E '^test ([[:alnum:]_]+::)*pixel3519_completed_udp_batch_reuses_storage_and_trim_releases_it [.][.][.] ok$' "$cargo_log"
grep -E '^test ([[:alnum:]_]+::)*pixel3519_refused_batch_stays_owned_until_success [.][.][.] ok$' "$cargo_log"
grep -E '^test ([[:alnum:]_]+::)*pixel3520_payload_each_matches_original_fragments [.][.][.] ok$' "$cargo_log"
grep -E '^test ([[:alnum:]_]+::)*pixel3520_direct_vp9_rtp_matches_collecting_packetizer [.][.][.] ok$' "$cargo_log"
grep -E '^test ([[:alnum:]_]+::)*pixel3521_output_route_matches_eager_classification [.][.][.] ok$' "$cargo_log"
grep -E '^test ([[:alnum:]_]+::)*pixel3522_direct_batch_recycle_preserves_pending_and_pool [.][.][.] ok$' "$cargo_log"
say "VPNFLOW_PIXEL_CORE_BATCH_306_SHA256 NEXT_DIGESTS"
say "VPNFLOW_PIXEL_CORE_BATCH_306_TESTS PASS"
'''.replace("NEXT_DIGESTS", " ".join(digests_306)))
    # Validate actual generated shell, not the Python source spelling.
    overlay_commands = [
        f'python3 "${{{name}_file}}" "$src"\n'
        for name, _ in batch_files + next_files
    ]
    if any(s.count(command) != 1 for command in overlay_commands):
        raise SystemExit("306 overlay command missing or duplicated")
    positions = [s.index(command) for command in overlay_commands]
    if positions != sorted(positions) or positions[-1] >= s.index('$cargo_ test --locked -p olc-vp8channel'):
        raise SystemExit("306 overlay order invalid")
    gate = s.index('say "VPNFLOW_PIXEL_CORE_BATCH_306_TESTS PASS"')
    for suite in ("olc-vp8channel", "olc-kcp", "olc-rtc --lib", "ghostlane-runtime --lib", "olc-client --lib copy::tests", "olc-mtslink --lib)"):
        if s.index("$cargo_ test --locked -p " + suite) >= gate:
            raise SystemExit("306 success gate before suite: " + suite)
# 35.6.307: keep the complete tested 306 stack. New worker profile,
# connection timing diagnostics, bounded drain, and redundant KCP peek removal.
if os.environ.get("VPNFLOW_PIXEL_CORE_BATCH_307") == "1":
    if os.environ.get("VPNFLOW_PIXEL_CORE_BATCH_306") != "1":
        raise SystemExit("307 requires the complete 306 stack")
    files_307 = [
        ("plane_drain", "pixel3523/prepare_plane_drain.py"),
        ("three_workers", "pixel3524/prepare_android_three_workers.py"),
        ("switch_trace", "pixel3525/prepare_switch_phase_trace.py"),
        ("body_read", "pixel3526/prepare_kcp_body_read.py"),
        ("switch_matrix", "pixel3524/runtime_switch_matrix.rs"),
    ]
    install_307 = []
    digests_307 = []
    for name, relative in files_307:
        digest = hashlib.sha256((Path(__file__).parent / relative).read_bytes()).hexdigest()
        digests_307.append(digest)
        install_307.extend([
            f'{name}_file="$candidate_dir/../{relative}"',
            f'test "$(sha256sum "${{{name}_file}}" | cut -d \' \' -f 1)" = "{digest}"',
        ])
        if name == "switch_matrix":
            install_307.append('mkdir -p "$src/crates/ghostlane-runtime/tests"')
            install_307.append('cp "$switch_matrix_file" "$src/crates/ghostlane-runtime/tests/pixel307_switch.rs"')
        elif name != "three_workers":
            install_307.append(f'python3 "${{{name}_file}}" "$src"')
    anchor = 'python3 "${kcp_batch_recycle_file}" "$src"\n'
    replace(anchor, anchor + '\n'.join(install_307) + '\ngit -C "$src" diff --check\n')
    # The 358 fixture is copied only after the nested overlay chain.
    # Install its dependent patch after that copy, not in the chain.
    fixture_copy = 'cp "$matrix_file" "$src/crates/ghostlane-runtime/tests/pixel358_runtime.rs"\n'
    replace(fixture_copy, fixture_copy + 'python3 "${three_workers_file}" "$src"\ngit -C "$src" diff --check\n')
    replace('say "VPNFLOW_PIXEL_CORE_BATCH_306_TESTS PASS"\n', '''say "VPNFLOW_PIXEL_CORE_BATCH_306_TESTS PASS"
grep -Ex 'test ([[:alnum:]_]+::)*pixel3523_drain_retains_only_bounded_buffers_across_both_queues [.][.][.] ok' "$cargo_log"
grep -Ex 'test ([[:alnum:]_]+::)*pixel3526_body_read_matches_306_across_partial_and_empty_queue [.][.][.] ok' "$cargo_log"
grep -Ex 'test ([[:alnum:]_]+::)*pixel358_only_android_worker_count_changes [.][.][.] ok' "$cargo_log"
(cd "$src" && $cargo_ test --locked -p olc-client --lib socks::tests) 2>&1 | tee -a "$cargo_log"
(cd "$src" && $cargo_ test --locked -p olc-client --lib dns::tests) 2>&1 | tee -a "$cargo_log"
grep -Ex 'test ([[:alnum:]_]+::)*no_login_answers_method_zero_and_reads_a_connect [.][.][.] ok' "$cargo_log"
grep -Ex 'test ([[:alnum:]_]+::)*a_tcp_exchange_is_length_prefixed [.][.][.] ok' "$cargo_log"
for mode in paced saturated; do
    for workers in 2 3 4 6 6 4 3 2 3 2 6 4; do
        (cd "$src" && VPNFLOW_WORKERS="$workers" VPNFLOW_SWITCH_MODE="$mode" $cargo_ test --locked --release -p ghostlane-runtime --test pixel307_switch -- --nocapture) 2>&1 | tee -a "$cargo_log"
    done
    for workers in 2 3 4 6; do
        test "$(grep -c "^PIXEL307_SWITCH mode=$mode workers=$workers n=80 " "$cargo_log")" -eq 3
    done
done
say "VPNFLOW_PIXEL_CORE_BATCH_307_SHA256 DIGESTS307"
say "VPNFLOW_PIXEL_CORE_BATCH_307_TESTS PASS"
'''.replace("DIGESTS307", " ".join(digests_307)))
    commands = [f'python3 "${{{name}_file}}" "$src"\n' for name, _ in files_307[:-1] if name != "three_workers"]
    commands.append('cp "$switch_matrix_file" "$src/crates/ghostlane-runtime/tests/pixel307_switch.rs"\n')
    commands.append(fixture_copy)
    commands.append('python3 "${three_workers_file}" "$src"\n')
    if any(s.count(command) != 1 for command in commands):
        raise SystemExit("307 overlay command missing or duplicated")
    positions_307 = [s.index(command) for command in commands]
    if positions_307 != sorted(positions_307) or positions_307[-1] >= s.index('$cargo_ test --locked -p olc-vp8channel'):
        raise SystemExit("307 overlay order invalid")
    if s.index('mkdir -p "$src/crates/ghostlane-runtime/tests"\n') >= s.index(commands[3]):
        raise SystemExit("307 runtime fixture directory order invalid")
    gate_307 = s.index('say "VPNFLOW_PIXEL_CORE_BATCH_307_TESTS PASS"')
    for suite in ("olc-client --lib socks::tests", "olc-client --lib dns::tests"):
        if s.index("$cargo_ test --locked -p " + suite) >= gate_307:
            raise SystemExit("307 test gate ordering invalid")
# 308: energy-first profile, preserve 307 transport and test gates.
if os.environ.get("VPNFLOW_PIXEL_CORE_BATCH_308") == "1":
    if os.environ.get("VPNFLOW_PIXEL_CORE_BATCH_307") != "1":
        raise SystemExit("308 requires complete 307 stack")
    files_308 = [
        ("single_frame", "pixel3528/prepare_vp9_single_frame.py"),
        ("owned_dns", "pixel3529/prepare_dns_owned_frame.py"),
        ("two_workers", "pixel3530/prepare_android_two_workers.py"),
        ("warm_smux", "pixel3531/prepare_smux_warm_pool.py"),
        ("borrow_dns", "pixel3532/prepare_dns_borrowed_response.py"),
    ]
    install_308 = []
    digests_308 = []
    for name, relative in files_308:
        digest = hashlib.sha256((Path(__file__).parent / relative).read_bytes()).hexdigest()
        digests_308.append(digest)
        install_308.extend([
            f'{name}_file="$candidate_dir/../{relative}"',
            f'test "$(sha256sum "${{{name}_file}}" | cut -d \' \' -f 1)" = "{digest}"',
            f'python3 "${{{name}_file}}" "$src"',
        ])
    anchor_308 = 'python3 "${three_workers_file}" "$src"\n'
    replace(anchor_308, anchor_308 + '\n'.join(install_308) + '\ngit -C "$src" diff --check\n')
    replace('say "VPNFLOW_PIXEL_CORE_BATCH_307_TESTS PASS"\n', '''say "VPNFLOW_PIXEL_CORE_BATCH_307_TESTS PASS"
(cd "$src" && $cargo_ test --locked -p olc-smux --lib --test semantics --test window --test golden) 2>&1 | tee -a "$cargo_log"
grep -Ex 'test ([[:alnum:]_]+::)*pixel3528_single_packet_vp9_matches_assembly_and_avoids_frame_copy [.][.][.] ok' "$cargo_log"
grep -Ex 'test ([[:alnum:]_]+::)*pixel3528_single_frame_state_matches_reference_on_malformed_and_partial [.][.][.] ok' "$cargo_log"
grep -Ex 'test ([[:alnum:]_]+::)*pixel3529_owned_dns_frame_matches_original_bytes [.][.][.] ok' "$cargo_log"
grep -Ex 'test ([[:alnum:]_]+::)*pixel3529_preframed_dns_exchange_preserves_short_io_and_empty_answer [.][.][.] ok' "$cargo_log"
grep -Ex 'test ([[:alnum:]_]+::)*pixel3531_small_warm_pool_respects_cap_and_explicit_release [.][.][.] ok' "$cargo_log"
grep -Ex 'test ([[:alnum:]_]+::)*pixel3532_fwd_dns_response_borrows_only_unchanged_bytes [.][.][.] ok' "$cargo_log"
grep -Ex 'test ([[:alnum:]_]+::)*an_idle_stream_holds_no_payload_memory [.][.][.] ok' "$cargo_log"
grep -Ex 'test ([[:alnum:]_]+::)*close_and_half_close_follow_go [.][.][.] ok' "$cargo_log"
say "VPNFLOW_PIXEL_CORE_BATCH_308_SHA256 DIGESTS308"
say "VPNFLOW_PIXEL_CORE_BATCH_308_TESTS PASS"
'''.replace("DIGESTS308", " ".join(digests_308)))
    commands_308 = [f'python3 "${{{name}_file}}" "$src"\n' for name, _ in files_308]
    if any(s.count(command) != 1 for command in commands_308):
        raise SystemExit("308 overlay command missing or duplicated")
    positions_308 = [s.index(command) for command in commands_308]
    if positions_308 != sorted(positions_308) or positions_308[0] <= s.index(anchor_308) or positions_308[-1] >= s.index("$cargo_ test --locked -p olc-vp8channel"):
        raise SystemExit("308 overlay order invalid")
    gate_308 = s.index('say "VPNFLOW_PIXEL_CORE_BATCH_308_TESTS PASS"')
    if s.index('say "VPNFLOW_PIXEL_CORE_BATCH_307_TESTS PASS"') >= gate_308 or s.index("$cargo_ test --locked -p olc-smux --lib --test semantics --test window --test golden") >= gate_308:
        raise SystemExit("308 gate order invalid")
# 309: actual MTS VP9 data/control path; keep all proven 308 gates.
if os.environ.get("VPNFLOW_PIXEL_CORE_BATCH_309") == "1":
    if os.environ.get("VPNFLOW_PIXEL_CORE_BATCH_308") != "1":
        raise SystemExit("309 requires complete 308 stack")
    files_309 = [
        ("trace_clock", "pixel3533/prepare_trace_clock_gate.py"),
        ("receive_ack", "pixel3534/prepare_receive_ack_stamp.py"),
        ("plane_external", "pixel3537/prepare_plane_external_record.py"),
        ("plane_read", "pixel3538/prepare_plane_read_waker.py"),
    ]
    install_309 = []
    digests_309 = []
    for name, relative in files_309:
        digest = hashlib.sha256((Path(__file__).parent / relative).read_bytes()).hexdigest()
        digests_309.append(digest)
        install_309.extend([
            f'{name}_file="$candidate_dir/../{relative}"',
            f'test "$(sha256sum "${{{name}_file}}" | cut -d \' \' -f 1)" = "{digest}"',
            f'python3 "${{{name}_file}}" "$src"',
        ])
    anchor_309 = 'python3 "${borrow_dns_file}" "$src"\n'
    replace(anchor_309, anchor_309 + '\n'.join(install_309) + '\ngit -C "$src" diff --check\n')
    replace('say "VPNFLOW_PIXEL_CORE_BATCH_308_TESTS PASS"\n', '''say "VPNFLOW_PIXEL_CORE_BATCH_308_TESTS PASS"
(cd "$src" && $cargo_ test --locked -p olc-muxconn --lib) 2>&1 | tee -a "$cargo_log"
(cd "$src" && $cargo_ test --locked -p olc-client --lib plane::pixel3538_tests) 2>&1 | tee -a "$cargo_log"
(cd "$src" && $cargo_ test --locked -p olc-client --lib vp8link::tests) 2>&1 | tee -a "$cargo_log"
grep -Ex 'test ([[:alnum:]_]+::)*pixel3534_receive_ack_stamp_matches_full_parser [.][.][.] ok' "$cargo_log"
grep -Ex 'test ([[:alnum:]_]+::)*pixel3537_external_record_matches_original_wire_and_counter [.][.][.] ok' "$cargo_log"
grep -Ex 'test ([[:alnum:]_]+::)*pixel3538_plane_prefix_reads_only_available_bytes [.][.][.] ok' "$cargo_log"
grep -Ex 'test ([[:alnum:]_]+::)*pixel3538_plane_waker_preserves_identity_and_replacement [.][.][.] ok' "$cargo_log"
grep -Ex 'test ([[:alnum:]_]+::)*both_planes_queues_count_as_the_lanes_unread_bytes [.][.][.] ok' "$cargo_log"
say "VPNFLOW_PIXEL_CORE_BATCH_309_SHA256 DIGESTS309"
say "VPNFLOW_PIXEL_CORE_BATCH_309_TESTS PASS"
'''.replace("DIGESTS309", " ".join(digests_309)))
    commands_309 = [f'python3 "${{{name}_file}}" "$src"\n' for name, _ in files_309]
    if any(s.count(command) != 1 for command in commands_309):
        raise SystemExit("309 overlay command missing or duplicated")
    positions_309 = [s.index(command) for command in commands_309]
    if positions_309 != sorted(positions_309) or positions_309[0] <= s.index(anchor_309) or positions_309[-1] >= s.index("$cargo_ test --locked -p olc-vp8channel"):
        raise SystemExit("309 overlay order invalid")
    gate_309 = s.index('say "VPNFLOW_PIXEL_CORE_BATCH_309_TESTS PASS"')
    if s.index('say "VPNFLOW_PIXEL_CORE_BATCH_308_TESTS PASS"') >= gate_309:
        raise SystemExit("309 gate order invalid")
    for suite in ["olc-muxconn --lib","olc-client --lib plane::pixel3538_tests","olc-client --lib vp8link::tests"]:
        if s.index("$cargo_ test --locked -p " + suite) >= gate_309:
            raise SystemExit("309 suite after gate: " + suite)
# 310: keep the complete tested 309 stack; add conservative plane and counter changes.
if os.environ.get("VPNFLOW_PIXEL_CORE_BATCH_310") == "1":
    if os.environ.get("VPNFLOW_PIXEL_CORE_BATCH_309") != "1":
        raise SystemExit("310 requires complete 309 stack")
    files_310 = [
        ("zero_counter", "pixel3539/prepare_zero_counter_rmw.py"),
        ("single_lock", "pixel3540/prepare_plane_single_lock.py"),
        ("plane_regression", "pixel3541/prepare_vp9_plane_regression.py"),
    ]
    install_310 = []
    digests_310 = []
    for name, relative in files_310:
        digest = hashlib.sha256((Path(__file__).parent / relative).read_bytes()).hexdigest()
        digests_310.append(digest)
        install_310.extend([
            f'{name}_file="$candidate_dir/../{relative}"',
            f'test "$(sha256sum "${{{name}_file}}" | cut -d \' \' -f 1)" = "{digest}"',
            f'python3 "${{{name}_file}}" "$src"',
        ])
    anchor_310 = 'python3 "${plane_read_file}" "$src"\n'
    replace(anchor_310, anchor_310 + '\n'.join(install_310) + '\ngit -C "$src" diff --check\n')
    replace('say "VPNFLOW_PIXEL_CORE_BATCH_309_TESTS PASS"\n', '''say "VPNFLOW_PIXEL_CORE_BATCH_309_TESTS PASS"
grep -Ex 'test ([[:alnum:]_]+::)*pixel3539_zero_payload_records_keep_liveness_counters_exact [.][.][.] ok' "$cargo_log"
grep -Ex 'test ([[:alnum:]_]+::)*pixel3540_take_record_and_writer_preserves_slot_notifications [.][.][.] ok' "$cargo_log"
grep -Ex 'test ([[:alnum:]_]+::)*pixel3541_vp9_plane_bidirectional_records_and_close [.][.][.] ok' "$cargo_log"
say "VPNFLOW_PIXEL_CORE_BATCH_310_SHA256 DIGESTS310"
say "VPNFLOW_PIXEL_CORE_BATCH_310_TESTS PASS"
'''.replace("DIGESTS310", " ".join(digests_310)))
    commands_310 = [f'python3 "${{{name}_file}}" "$src"\n' for name, _ in files_310]
    if any(s.count(command) != 1 for command in commands_310):
        raise SystemExit("310 overlay command missing or duplicated")
    positions_310 = [s.index(command) for command in commands_310]
    if positions_310 != sorted(positions_310) or positions_310[0] <= s.index(anchor_310) or positions_310[-1] >= s.index("$cargo_ test --locked -p olc-vp8channel"):
        raise SystemExit("310 overlay order invalid")
    gate_310 = s.index('say "VPNFLOW_PIXEL_CORE_BATCH_310_TESTS PASS"')
    if s.index('say "VPNFLOW_PIXEL_CORE_BATCH_309_TESTS PASS"') >= gate_310:
        raise SystemExit("310 gate order invalid")
    for suite in ["olc-muxconn --lib", "olc-client --lib plane::pixel3538_tests", "olc-client --lib vp8link::tests"]:
        if s.index("$cargo_ test --locked -p " + suite) >= gate_310:
            raise SystemExit("310 suite after gate: " + suite)
# 311: apply only selected, non-conflicting beta candidates before native tests.
if os.environ.get("VPNFLOW_PIXEL_CORE_BATCH_311") == "1":
    if os.environ.get("VPNFLOW_PIXEL_CORE_BATCH_310") != "1":
        raise SystemExit("311 requires verified 310 stack")
    files_311 = [
        ("beta311_0", "pixel3542/prepare_rtc_diagnostic_clock_gate.py"),
        ("beta311_1", "pixel3545/prepare_turn_direct_clock.py"),
        ("beta311_2", "pixel3546/prepare_log_stamp_direct.py"),
        ("beta311_3", "pixel3547/prepare_rtc_queue_telemetry_only.py"),
        ("beta311_4", "pixel3551/prepare_socks_credential_wipe.py"),
        ("beta311_5", "pixel3553/prepare_upstream_close_security.py"),
    ]
    install_311 = []
    digests_311 = []
    for name, relative in files_311:
        digest = hashlib.sha256((Path(__file__).parent / relative).read_bytes()).hexdigest()
        digests_311.append(digest)
        install_311.extend([
            f'{name}_file="$candidate_dir/../{relative}"',
            f'test "$(sha256sum "${{{name}_file}}" | cut -d \' \' -f 1)" = "{digest}"',
            f'python3 "${{{name}_file}}" "$src"',
        ])
    anchor_311 = 'python3 "${plane_regression_file}" "$src"\n'
    replace(anchor_311, anchor_311 + '\n'.join(install_311) + '\ngit -C "$src" diff --check\n')
    replace('say "VPNFLOW_PIXEL_CORE_BATCH_310_TESTS PASS"\n', '''say "VPNFLOW_PIXEL_CORE_BATCH_310_TESTS PASS"
(cd "$src" && $cargo_ test --locked -p olc-rtc --lib) 2>&1 | tee -a "$cargo_log"
(cd "$src" && $cargo_ test --locked -p olc-net --lib) 2>&1 | tee -a "$cargo_log"
(cd "$src" && $cargo_ test --locked -p olc-dion --lib) 2>&1 | tee -a "$cargo_log"
(cd "$src" && $cargo_ test --locked -p olc-client --lib config::) 2>&1 | tee -a "$cargo_log"
(cd "$src" && $cargo_ test --locked -p olc-client --lib carrier::) 2>&1 | tee -a "$cargo_log"
grep -Ex 'test ([[:alnum:]_]+::)*pixel3545_empty_turn_path_preserves_direct_and_poll_semantics [.][.][.] ok' "$cargo_log"
grep -Ex 'test ([[:alnum:]_]+::)*pixel3546_log_stamp_in_place_preserves_line_bytes [.][.][.] ok' "$cargo_log"
grep -Ex 'test ([[:alnum:]_]+::)*pixel3547_queue_telemetry_keeps_socket_admission_and_drops [.][.][.] ok' "$cargo_log"
grep -Ex 'test ([[:alnum:]_]+::)*pixel3553_provider_base_is_loopback_only [.][.][.] ok' "$cargo_log"
grep -Ex 'test ([[:alnum:]_]+::)*a_supervisor_that_dies_ends_the_session [.][.][.] ok' "$cargo_log"
say "VPNFLOW_PIXEL_CORE_BATCH_311_SHA256 DIGESTS311"
say "VPNFLOW_PIXEL_CORE_BATCH_311_TESTS PASS"
'''.replace("DIGESTS311", " ".join(digests_311)))
    commands_311 = [f'python3 "${{{name}_file}}" "$src"\n' for name, _ in files_311]
    if any(s.count(command) != 1 for command in commands_311):
        raise SystemExit("311 overlay command missing or duplicated")
    positions_311 = [s.index(command) for command in commands_311]
    if positions_311 != sorted(positions_311) or positions_311[0] <= s.index(anchor_311) or positions_311[-1] >= s.index("$cargo_ test --locked -p olc-vp8channel"):
        raise SystemExit("311 overlay order invalid")
    if s.index('say "VPNFLOW_PIXEL_CORE_BATCH_311_TESTS PASS"') <= s.index('say "VPNFLOW_PIXEL_CORE_BATCH_310_TESTS PASS"'):
        raise SystemExit("311 gate order invalid")
# 312: source-only candidates selected for owner-approved integration.
if os.environ.get("VPNFLOW_PIXEL_CORE_BATCH_312") == "1":
    if os.environ.get("VPNFLOW_PIXEL_CORE_BATCH_311") != "1":
        raise SystemExit("312 requires verified 311 stack")
    files_312 = [
        ("beta312_0", "pixel3555/prepare_reorder_allocation_accounting.py"),
        ("beta312_1", "pixel3556/prepare_batched_lane_experiment.py"),
        ("beta312_2", "pixel3557/prepare_plane_empty_read.py"),
        ("beta312_3", "pixel3558/prepare_smux_chunk_append.py"),
        ("beta312_4", "pixel3559/prepare_vp9_duplex_stability.py"),
        ("beta312_5", "pixel3560/prepare_kcp_empty_body.py"),
    ]
    install_312 = []
    digests_312 = []
    for name, relative in files_312:
        digest = hashlib.sha256((Path(__file__).parent / relative).read_bytes()).hexdigest()
        digests_312.append(digest)
        install_312.extend([
            f'{name}_file="$candidate_dir/../{relative}"',
            f'test "$(sha256sum "${{{name}_file}}" | cut -d \' \' -f 1)" = "{digest}"',
            f'python3 "${{{name}_file}}" "$src"',
        ])
    anchor_312 = 'python3 "${beta311_5_file}" "$src"\n'
    replace(anchor_312, anchor_312 + '\n'.join(install_312) + '\ngit -C "$src" diff --check\n')
    replace('say "VPNFLOW_PIXEL_CORE_BATCH_311_TESTS PASS"\n', '''say "VPNFLOW_PIXEL_CORE_BATCH_311_TESTS PASS"
(cd "$src" && $cargo_ test --locked -p olc-client --lib lane::tests) 2>&1 | tee -a "$cargo_log"
grep -Ex 'test ([[:alnum:]_]+::)*pixel3555_reorder_capacity_matches_scan_under_loss_and_wrap [.][.][.] ok' "$cargo_log"
grep -Ex 'test ([[:alnum:]_]+::)*pixel3555_resident_capacity_matches_scan_across_seeded_traffic [.][.][.] ok' "$cargo_log"
grep -Ex 'test ([[:alnum:]_]+::)*pixel3535_lane_prefix_matches_receiver_and_initializes_only_consumed_bytes [.][.][.] ok' "$cargo_log"
grep -Ex 'test ([[:alnum:]_]+::)*pixel3536_queued_batch_keeps_deadline_and_required_kicks [.][.][.] ok' "$cargo_log"
grep -Ex 'test ([[:alnum:]_]+::)*pixel3556_empty_batched_read_is_ready_without_registration [.][.][.] ok' "$cargo_log"
grep -Ex 'test ([[:alnum:]_]+::)*pixel3558_frame_append_matches_two_pushes_at_every_chunk_offset [.][.][.] ok' "$cargo_log"
grep -Ex 'test ([[:alnum:]_]+::)*pixel3558_max_frame_after_partial_read_and_at_chunk_boundaries [.][.][.] ok' "$cargo_log"
grep -Ex 'test ([[:alnum:]_]+::)*pixel3559_vp9_mixed_duplex_idle_resume_and_close [.][.][.] ok' "$cargo_log"
grep -Ex 'test ([[:alnum:]_]+::)*pixel3560_empty_push_before_body_does_not_allocate_or_change_window [.][.][.] ok' "$cargo_log"
say "VPNFLOW_PIXEL_CORE_BATCH_312_SHA256 DIGESTS312"
say "VPNFLOW_PIXEL_CORE_BATCH_312_TESTS PASS"
'''.replace("DIGESTS312", " ".join(digests_312)))
    commands_312 = [f'python3 "${{{name}_file}}" "$src"\n' for name, _ in files_312]
    if any(s.count(command) != 1 for command in commands_312):
        raise SystemExit("312 overlay command missing or duplicated")
    positions_312 = [s.index(command) for command in commands_312]
    if positions_312 != sorted(positions_312) or positions_312[0] <= s.index(anchor_312) or positions_312[-1] >= s.index("$cargo_ test --locked -p olc-vp8channel"):
        raise SystemExit("312 overlay order invalid")
    if s.index('say "VPNFLOW_PIXEL_CORE_BATCH_312_TESTS PASS"') <= s.index('say "VPNFLOW_PIXEL_CORE_BATCH_311_TESTS PASS"'):
        raise SystemExit("312 gate order invalid")
# 313: apply the complete reviewed source overlay before any host/native compilation.
if os.environ.get("VPNFLOW_PIXEL_CORE_BATCH_313") == "1":
    if os.environ.get("VPNFLOW_PIXEL_CORE_BATCH_312") != "1":
        raise SystemExit("313 requires verified 312 stack")
    import subprocess
    preflight = Path(__file__).parent / "preflight_313.py"
    manifest_out = subprocess.check_output(
        [sys.executable, str(preflight), "--manifest"], text=True
    )
    native_manifest = next(line.split()[-1] for line in manifest_out.splitlines()
                           if line.startswith("OBHODUS_313_MANIFEST native "))
    tests_313 = subprocess.check_output(
        [sys.executable, str(preflight), "--native-test-names"], text=True
    ).splitlines()
    if len(tests_313) != 20 or len(set(tests_313)) != len(tests_313):
        raise SystemExit("Unexpected 313 test inventory")
    anchor_313 = 'python3 "${beta312_5_file}" "$src"\n'
    install_313 = '''preflight313="$candidate_dir/../preflight_313.py"
test "$(python3 "$preflight313" --manifest | awk '$1=="OBHODUS_313_MANIFEST" && $2=="native" {print $3}')" = "DIGEST313"
python3 "$preflight313" native "$src"
git -C "$src" diff --check
'''.replace("DIGEST313", native_manifest)
    replace(anchor_313, anchor_313 + install_313)
    test_gate_313 = '''say "VPNFLOW_PIXEL_CORE_BATCH_312_TESTS PASS"
# The earlier full VP8, KCP and SMUX suites already cover their new tests.
# Explicitly run the new olc-client tests, beyond old selective module filters.
(cd "$src" && $cargo_ test --locked -p olc-client --lib pixel35) 2>&1 | tee -a "$cargo_log"
'''
    for name in tests_313:
        test_gate_313 += f"grep -Ex 'test ([[:alnum:]_]+::)*{name} [.][.][.] ok' \"$cargo_log\"\n"
    test_gate_313 += f'say "VPNFLOW_PIXEL_CORE_BATCH_313_SHA256 {native_manifest}"\n'
    test_gate_313 += 'say "VPNFLOW_PIXEL_CORE_BATCH_313_TESTS PASS"\n'
    replace('say "VPNFLOW_PIXEL_CORE_BATCH_312_TESTS PASS"\n', test_gate_313)
    command_313 = 'python3 "$preflight313" native "$src"'
    if s.count(command_313) != 1 or not (
        s.index(anchor_313) < s.index(command_313) < s.index("$cargo_ test --locked -p olc-vp8channel")
    ):
        raise SystemExit("313 native overlay order invalid")
    if s.index('say "VPNFLOW_PIXEL_CORE_BATCH_313_TESTS PASS"') <= s.index('say "VPNFLOW_PIXEL_CORE_BATCH_312_TESTS PASS"'):
        raise SystemExit("313 gate order invalid")
# 314: owner-approved conservative native candidate; keep 3588 out of the APK.
if os.environ.get("VPNFLOW_PIXEL_CORE_BATCH_314") == "1":
    if os.environ.get("VPNFLOW_PIXEL_CORE_BATCH_313") != "1":
        raise SystemExit("314 requires verified 313 stack")
    import subprocess
    preflight314 = Path(__file__).parent / "preflight_314.py"
    manifest_out314 = subprocess.check_output(
        [sys.executable, str(preflight314), "--manifest"], text=True
    )
    native_manifest314 = next(line.split()[-1] for line in manifest_out314.splitlines()
                              if line.startswith("OBHODUS_314_MANIFEST native "))
    tests_314 = subprocess.check_output(
        [sys.executable, str(preflight314), "--native-test-names"], text=True
    ).splitlines()
    if len(tests_314) != 3 or len(set(tests_314)) != 3:
        raise SystemExit("Unexpected 314 test inventory")
    anchor_314 = 'python3 "$preflight313" native "$src"\n'
    install_314 = '''preflight314="$candidate_dir/../preflight_314.py"
test "$(python3 "$preflight314" --manifest | awk '$1=="OBHODUS_314_MANIFEST" && $2=="native" {print $3}')" = "DIGEST314"
python3 "$preflight314" native "$src"
git -C "$src" diff --check
'''.replace("DIGEST314", native_manifest314)
    replace(anchor_314, anchor_314 + install_314)
    gate_314 = '''say "VPNFLOW_PIXEL_CORE_BATCH_313_TESTS PASS"
(cd "$src" && $cargo_ test --locked -p olc-vp8channel --lib pixel3589) 2>&1 | tee -a "$cargo_log"
(cd "$src" && $cargo_ test --locked -p olc-mtslink --lib pixel3590) 2>&1 | tee -a "$cargo_log"
'''
    for name in tests_314:
        gate_314 += f"grep -Ex 'test ([[:alnum:]_]+::)*{name} [.][.][.] ok' \"$cargo_log\"\n"
    gate_314 += f'say "VPNFLOW_PIXEL_CORE_BATCH_314_SHA256 {native_manifest314}"\n'
    gate_314 += 'say "VPNFLOW_PIXEL_CORE_BATCH_314_TESTS PASS"\n'
    replace('say "VPNFLOW_PIXEL_CORE_BATCH_313_TESTS PASS"\n', gate_314)
    command_314 = 'python3 "$preflight314" native "$src"'
    if s.count(command_314) != 1 or not (
        s.index(anchor_314) < s.index(command_314) < s.index("$cargo_ test --locked -p olc-vp8channel")
    ):
        raise SystemExit("314 native overlay order invalid")
    if s.index('say "VPNFLOW_PIXEL_CORE_BATCH_314_TESTS PASS"') <= s.index('say "VPNFLOW_PIXEL_CORE_BATCH_313_TESTS PASS"'):
        raise SystemExit("314 gate order invalid")
# 315: owner-approved preview with a bounded 250 ms MTS Link idle experiment.
if os.environ.get("VPNFLOW_PIXEL_CORE_BATCH_315") == "1":
    if os.environ.get("VPNFLOW_PIXEL_CORE_BATCH_314") != "1":
        raise SystemExit("315 requires verified 314 stack")
    import subprocess
    preflight315 = Path(__file__).parent / "preflight_315.py"
    manifest_out315 = subprocess.check_output(
        [sys.executable, str(preflight315), "--manifest-native"], text=True
    )
    native_manifest315 = next(line.split()[-1] for line in manifest_out315.splitlines()
                              if line.startswith("OBHODUS_315_MANIFEST native "))
    tests_315 = subprocess.check_output(
        [sys.executable, str(preflight315), "--native-test-names"], text=True
    ).splitlines()
    if len(tests_315) != 4 or len(set(tests_315)) != 4:
        raise SystemExit("Unexpected 315 test inventory")
    anchor_315 = 'python3 "$preflight314" native "$src"\n'
    install_315 = '''preflight315="$candidate_dir/../preflight_315.py"
test "$(python3 "$preflight315" --manifest-native | awk '$1=="OBHODUS_315_MANIFEST" && $2=="native" {print $3}')" = "DIGEST315"
python3 "$preflight315" native "$src"
git -C "$src" diff --check
'''.replace("DIGEST315", native_manifest315)
    replace(anchor_315, anchor_315 + install_315)
    gate_315 = 'say "VPNFLOW_PIXEL_CORE_BATCH_314_TESTS PASS"\n'
    # The full olc-vp8channel suite earlier already executes these tests.
    for name in tests_315:
        gate_315 += f"grep -Ex 'test ([[:alnum:]_]+::)*{name} [.][.][.] ok' \"$cargo_log\"\n"
    gate_315 += 'grep -Fx "test transport::wake_lab_tests::pixel353_idle_clock_preserves_carrier_and_wakes_datagram ... ok" "$cargo_log"\n'
    gate_315 += f'say "VPNFLOW_PIXEL_CORE_BATCH_315_SHA256 {native_manifest315}"\n'
    gate_315 += 'say "VPNFLOW_PIXEL_CORE_BATCH_315_PROFILE android-mtslink-vp9-quiet-250ms"\n'
    gate_315 += 'say "VPNFLOW_PIXEL_CORE_BATCH_315_TESTS PASS"\n'
    replace('say "VPNFLOW_PIXEL_CORE_BATCH_314_TESTS PASS"\n', gate_315)
    command_315 = 'python3 "$preflight315" native "$src"'
    if s.count(command_315) != 1 or not (
        s.index(anchor_315) < s.index(command_315) < s.index("$cargo_ test --locked -p olc-vp8channel")
    ):
        raise SystemExit("315 native overlay order invalid")
    if s.index('say "VPNFLOW_PIXEL_CORE_BATCH_315_TESTS PASS"') <= s.index('say "VPNFLOW_PIXEL_CORE_BATCH_314_TESTS PASS"'):
        raise SystemExit("315 gate order invalid")
# 318: one isolated native candidate. Do not mix the unmeasured UDP visitor.
if os.environ.get("VPNFLOW_PIXEL_CORE_BATCH_318") == "1":
    if os.environ.get("VPNFLOW_PIXEL_CORE_BATCH_315") != "1":
        raise SystemExit("318 requires verified 315 stack")
    import subprocess
    preflight318 = Path(__file__).parent / "preflight_318_native.py"
    manifest_out318 = subprocess.check_output(
        [sys.executable, str(preflight318), "--candidate", "3612", "--manifest"], text=True
    )
    native_manifest318 = next(line.split()[-1] for line in manifest_out318.splitlines()
                              if line.startswith("OBHODUS_318_NATIVE_MANIFEST 3612 "))
    anchor_318 = 'python3 "$preflight315" native "$src"\n'
    install_318 = '''preflight318="$candidate_dir/../preflight_318_native.py"
test "$(python3 "$preflight318" --candidate 3612 --manifest | awk '$1=="OBHODUS_318_NATIVE_MANIFEST" && $2=="3612" {print $3}')" = "DIGEST318"
python3 "$preflight318" --candidate 3612 "$src"
git -C "$src" diff --check
'''.replace("DIGEST318", native_manifest318)
    replace(anchor_318, anchor_318 + install_318)
    gate_318 = '''say "VPNFLOW_PIXEL_CORE_BATCH_315_TESTS PASS"
grep -Fx "test channel::pixel3612_idle_reservation_tests::pixel3612_reservation_matches_reference_across_lifecycle_and_work ... ok" "$cargo_log"
say "VPNFLOW_PIXEL_CORE_BATCH_318_SHA256 DIGEST318"
say "VPNFLOW_PIXEL_CORE_BATCH_318_TESTS PASS"
'''.replace("DIGEST318", native_manifest318)
    replace('say "VPNFLOW_PIXEL_CORE_BATCH_315_TESTS PASS"\n', gate_318)
    command_318 = 'python3 "$preflight318" --candidate 3612 "$src"'
    if s.count(command_318) != 1 or not (
        s.index(anchor_318) < s.index(command_318) < s.index("$cargo_ test --locked -p olc-vp8channel")
    ):
        raise SystemExit("318 native overlay order invalid")
    if s.index('say "VPNFLOW_PIXEL_CORE_BATCH_318_TESTS PASS"') <= s.index('say "VPNFLOW_PIXEL_CORE_BATCH_315_TESTS PASS"'):
        raise SystemExit("318 gate order invalid")

# 324 experimental native candidate, opt-in only after the verified 318 stack.
if os.environ.get("VPNFLOW_PIXEL_CORE_BATCH_324") == "1":
    if os.environ.get("VPNFLOW_PIXEL_CORE_BATCH_318") != "1":
        raise SystemExit("324 requires verified 318 stack")
    import subprocess
    preflight324 = Path(__file__).parent / "preflight_324_native.py"
    manifest_out324 = subprocess.check_output(
        [sys.executable, str(preflight324), "--manifest"], text=True
    ).strip()
    native_manifest324 = manifest_out324.split()[-1]
    if len(native_manifest324) != 64 or any(c not in "0123456789abcdef" for c in native_manifest324):
        raise SystemExit("invalid 324 manifest")
    anchor_324 = 'python3 "$preflight318" --candidate 3612 "$src"\n'
    install_324 = '''preflight324="$candidate_dir/../preflight_324_native.py"
test "$(python3 "$preflight324" --manifest | awk '$1=="OBHODUS_324_NATIVE_MANIFEST" {print $2}')" = "DIGEST324"
python3 "$preflight324" "$src"
git -C "$src" diff --check
'''.replace("DIGEST324", native_manifest324)
    replace(anchor_324, anchor_324 + install_324)
    gate_324 = '''say "VPNFLOW_PIXEL_CORE_BATCH_318_TESTS PASS"
grep -Ex 'test ([[:alnum:]_]+::)*pixel3618_deframer_matches_eager_compaction_across_chunking [.][.][.] ok' "$cargo_log"
grep -Ex 'test ([[:alnum:]_]+::)*pixel3618_partial_frame_uses_tail_and_compacts_when_needed [.][.][.] ok' "$cargo_log"
say "VPNFLOW_PIXEL_CORE_BATCH_324_SHA256 DIGEST324"
say "VPNFLOW_PIXEL_CORE_BATCH_324_TESTS PASS"
'''.replace("DIGEST324", native_manifest324)
    replace('say "VPNFLOW_PIXEL_CORE_BATCH_318_TESTS PASS"\n', gate_324)
    if s.index('$cargo_ test --locked -p olc-rtc --lib)') >= s.index('say "VPNFLOW_PIXEL_CORE_BATCH_324_TESTS PASS"'):
        raise SystemExit("324 full RTC suite must precede pass gate")
    command_324 = 'python3 "$preflight324" "$src"'
    if s.count(command_324) != 1 or not (
        s.index(anchor_324) < s.index(command_324) < s.index("$cargo_ test --locked -p olc-vp8channel")
    ):
        raise SystemExit("324 native overlay order invalid")
    if s.index('say "VPNFLOW_PIXEL_CORE_BATCH_324_TESTS PASS"') <= s.index('say "VPNFLOW_PIXEL_CORE_BATCH_318_TESTS PASS"'):
        raise SystemExit("324 gate order invalid")


# 326: only the two KCP candidates validated against the entire shipped 324 tree.
if os.environ.get("VPNFLOW_PIXEL_CORE_BATCH_326") == "1":
    if os.environ.get("VPNFLOW_PIXEL_CORE_BATCH_324") != "1":
        raise SystemExit("326 requires verified 324 stack")
    import subprocess
    preflight326 = Path(__file__).parent / "preflight_326_native.py"
    manifest326 = subprocess.check_output(
        [sys.executable, str(preflight326), "--manifest"], text=True
    ).strip().split()[-1]
    if len(manifest326) != 64 or any(c not in "0123456789abcdef" for c in manifest326):
        raise SystemExit("invalid 326 manifest")
    anchor326 = 'python3 "$preflight324" "$src"\n'
    install326 = '''preflight326="$candidate_dir/../preflight_326_native.py"
test "$(python3 "$preflight326" --manifest | awk '$1=="OBHODUS_326_NATIVE_MANIFEST" {print $2}')" = "DIGEST326"
python3 "$preflight326" "$src"
git -C "$src" diff --check
'''.replace("DIGEST326", manifest326)
    replace(anchor326, anchor326 + install326)
    gate326 = '''say "VPNFLOW_PIXEL_CORE_BATCH_324_TESTS PASS"
grep -Ex 'test frames::tests::pixel3622_delivery_scan_matches_legacy_with_late_writes_and_wrap [.][.][.] ok' "$cargo_log"
grep -Ex 'test frames::tests::pixel3622_no_eligible_bucket_skips_scan_but_late_push_rearms [.][.][.] ok' "$cargo_log"
grep -Ex 'test lane::tests::pixel3623_health_samples_are_bounded_and_reset_safe [.][.][.] ok' "$cargo_log"
say "VPNFLOW_PIXEL_CORE_BATCH_326_SHA256 DIGEST326"
say "VPNFLOW_PIXEL_CORE_BATCH_326_TESTS PASS"
'''.replace("DIGEST326", manifest326)
    replace('say "VPNFLOW_PIXEL_CORE_BATCH_324_TESTS PASS"\n', gate326)
    command326 = 'python3 "$preflight326" "$src"'
    if s.count(command326) != 1 or not (
        s.index(anchor326) < s.index(command326) < s.index("$cargo_ test --locked -p olc-vp8channel")
        < s.index('say "VPNFLOW_PIXEL_CORE_BATCH_326_TESTS PASS"')
    ):
        raise SystemExit("326 native overlay/test order invalid")


# 327: validated active-load sender wake gate and hardware CRC32C.
if os.environ.get("VPNFLOW_PIXEL_CORE_BATCH_327") == "1":
    if os.environ.get("VPNFLOW_PIXEL_CORE_BATCH_326") != "1":
        raise SystemExit("327 requires verified 326 stack")
    import subprocess
    preflight327 = Path(__file__).parent / "preflight_327_native.py"
    manifest327 = subprocess.check_output(
        [sys.executable, str(preflight327), "--manifest"], text=True
    ).strip().split()[-1]
    if len(manifest327) != 64 or any(c not in "0123456789abcdef" for c in manifest327):
        raise SystemExit("invalid 327 manifest")
    anchor327 = 'python3 "$preflight326" "$src"\n'
    install327 = '''preflight327="$candidate_dir/../preflight_327_native.py"
test "$(python3 "$preflight327" --manifest | awk '$1=="OBHODUS_327_NATIVE_MANIFEST" {print $2}')" = "DIGEST327"
python3 "$preflight327" "$src"
git -C "$src" diff --check
'''.replace("DIGEST327", manifest327)
    replace(anchor327, anchor327 + install327)
    gate327 = '''say "VPNFLOW_PIXEL_CORE_BATCH_326_TESTS PASS"
grep -Ex 'test transport::wake_lab_tests::pixel3624_blocked_senders_wake_only_when_window_opens_or_lifecycle_changes [.][.][.] ok' "$cargo_log"
grep -Ex 'test link::tests::pixel3625_dispatch_matches_portable_for_packet_sizes [.][.][.] ok' "$cargo_log"
(cd "$src" && $cargo_ test --locked -p olc-crc32c-arm --lib) 2>&1 | tee -a "$cargo_log"
grep -Ex 'test tests::pixel3625_hardware_matches_castagnoli_reference [.][.][.] ok' "$cargo_log"
say "VPNFLOW_PIXEL_CORE_BATCH_327_SHA256 DIGEST327"
say "VPNFLOW_PIXEL_CORE_BATCH_327_TESTS PASS"
'''.replace("DIGEST327", manifest327)
    replace('say "VPNFLOW_PIXEL_CORE_BATCH_326_TESTS PASS"\n', gate327)
    command327 = 'python3 "$preflight327" "$src"'
    if s.count(command327) != 1 or not (
        s.index(anchor327) < s.index(command327) < s.index("$cargo_ test --locked -p olc-vp8channel")
        < s.index('say "VPNFLOW_PIXEL_CORE_BATCH_327_TESTS PASS"')
    ):
        raise SystemExit("327 native overlay/test order invalid")
    if s.index("$cargo_ test --locked -p olc-kcp") >= s.index('say "VPNFLOW_PIXEL_CORE_BATCH_327_TESTS PASS"'):
        raise SystemExit("327 requires KCP suite before gate")


# 328: measured RTP duplicate reuse and ordered fast path.
if os.environ.get("VPNFLOW_PIXEL_CORE_BATCH_328") == "1":
    if os.environ.get("VPNFLOW_PIXEL_CORE_BATCH_327") != "1":
        raise SystemExit("328 requires verified 327 stack")
    import subprocess
    preflight328 = Path(__file__).parent / "preflight_328_native.py"
    manifest328 = subprocess.check_output(
        [sys.executable, str(preflight328), "--manifest"], text=True
    ).strip().split()[-1]
    if len(manifest328) != 64 or any(c not in "0123456789abcdef" for c in manifest328):
        raise SystemExit("invalid 328 manifest")
    anchor328 = 'python3 "$preflight327" "$src"\n'
    install328 = '''preflight328="$candidate_dir/../preflight_328_native.py"
test "$(python3 "$preflight328" --manifest | awk '$1=="OBHODUS_328_NATIVE_MANIFEST" {print $2}')" = "DIGEST328"
python3 "$preflight328" "$src"
git -C "$src" diff --check
'''.replace("DIGEST328", manifest328)
    replace(anchor328, anchor328 + install328)
    gate328 = '''say "VPNFLOW_PIXEL_CORE_BATCH_327_TESTS PASS"
grep -Ex 'test rtp_reader::tests::pixel3626_replacement_reuses_held_buffer_and_keeps_latest_packet [.][.][.] ok' "$cargo_log"
grep -Ex 'test rtp_reader::tests::pixel3626_reorder_matches_original_across_duplicate_gap_and_wrap [.][.][.] ok' "$cargo_log"
grep -Ex 'test rtp_reader::tests::pixel3627_ordered_bypass_matches_original_and_never_grows_queue [.][.][.] ok' "$cargo_log"
say "VPNFLOW_PIXEL_CORE_BATCH_328_SHA256 DIGEST328"
say "VPNFLOW_PIXEL_CORE_BATCH_328_TESTS PASS"
'''.replace("DIGEST328", manifest328)
    replace('say "VPNFLOW_PIXEL_CORE_BATCH_327_TESTS PASS"\n', gate328)
    command328 = 'python3 "$preflight328" "$src"'
    if s.count(command328) != 1 or not (
        s.index(anchor328) < s.index(command328) < s.index("$cargo_ test --locked -p olc-vp8channel")
        < s.index('say "VPNFLOW_PIXEL_CORE_BATCH_328_TESTS PASS"')
    ):
        raise SystemExit("328 native overlay/test order invalid")

# 330: post-blackout idle parking, sample accounting and safe KCP append.
if os.environ.get("VPNFLOW_PIXEL_CORE_BATCH_330") == "1":
    if os.environ.get("VPNFLOW_PIXEL_CORE_BATCH_328") != "1":
        raise SystemExit("330 requires verified 328 stack")
    import subprocess
    preflight330 = Path(__file__).parent / "preflight_330_native.py"
    manifest330 = subprocess.check_output(
        [sys.executable, str(preflight330), "--manifest"], text=True
    ).strip().split()[-1]
    if len(manifest330) != 64 or any(c not in "0123456789abcdef" for c in manifest330):
        raise SystemExit("invalid 330 manifest")
    anchor330 = 'python3 "$preflight328" "$src"\n'
    install330 = '''preflight330="$candidate_dir/../preflight_330_native.py"
test "$(python3 "$preflight330" --manifest | awk '$1=="OBHODUS_330_NATIVE_MANIFEST" {print $2}')" = "DIGEST330"
python3 "$preflight330" "$src"
git -C "$src" diff --check
'''.replace("DIGEST330", manifest330)
    replace(anchor330, anchor330 + install330)
    gate330 = '''say "VPNFLOW_PIXEL_CORE_BATCH_328_TESTS PASS"
grep -Ex 'test channel::pixel3630_meter::counts_real_admissions_refusals_peer_activity_and_session_reset [.][.][.] ok' "$cargo_log"
grep -Ex 'test channel::pixel3630_meter::capped_idle_requires_fresh_peer_and_no_pending_verdict_or_pacing [.][.][.] ok' "$cargo_log"
grep -Ex 'test transport::pixel3630::recovered_cap_matches_clean_idle_and_wakes_on_data [.][.][.] ok' "$cargo_log"
grep -Ex 'test transport::pixel3630::control_phase_and_recovery_preserve_delivery [.][.][.] ok' "$cargo_log"
grep -Ex 'test session::pixel3630::body_append_handles_full_window_fragments_reorder_and_remainders [.][.][.] ok' "$cargo_log"
say "VPNFLOW_PIXEL_CORE_BATCH_330_SHA256 DIGEST330"
say "VPNFLOW_PIXEL_CORE_BATCH_330_TESTS PASS"
'''.replace("DIGEST330", manifest330)
    replace('say "VPNFLOW_PIXEL_CORE_BATCH_328_TESTS PASS"\n', gate330)
    command330 = 'python3 "$preflight330" "$src"'
    if s.count(command330) != 1 or not (
        s.index(anchor330) < s.index(command330) < s.index("$cargo_ test --locked -p olc-vp8channel")
        < s.index('say "VPNFLOW_PIXEL_CORE_BATCH_330_TESTS PASS"')
    ):
        raise SystemExit("330 native overlay/test order invalid")

    if s.index("$cargo_ test --locked -p olc-kcp") >= s.index('say "VPNFLOW_PIXEL_CORE_BATCH_330_TESTS PASS"'):
        raise SystemExit("330 requires KCP suite before gate")

# 331: passively attribute idle decisions, interrupted dwell and carrier verdicts.
if os.environ.get("VPNFLOW_PIXEL_CORE_BATCH_331") == "1":
    if os.environ.get("VPNFLOW_PIXEL_CORE_BATCH_330") != "1":
        raise SystemExit("331 requires verified 330 stack")
    import subprocess
    preflight331 = Path(__file__).parent / "preflight_331_native.py"
    manifest331 = subprocess.check_output(
        [sys.executable, str(preflight331), "--manifest"], text=True
    ).strip().split()[-1]
    if len(manifest331) != 64 or any(c not in "0123456789abcdef" for c in manifest331):
        raise SystemExit("invalid 331 manifest")
    anchor331 = 'python3 "$preflight330" "$src"\n'
    install331 = '''preflight331="$candidate_dir/../preflight_331_native.py"
test "$(python3 "$preflight331" --manifest | awk '$1=="OBHODUS_331_NATIVE_MANIFEST" {print $2}')" = "DIGEST331"
python3 "$preflight331" "$src"
git -C "$src" diff --check
'''.replace("DIGEST331", manifest331)
    replace(anchor331, anchor331 + install331)
    expected331 = (
        "exact_partition_and_unchanged_output_with_or_without_meter",
        "one_interruption_per_dwell_even_with_multiple_packets",
        "other_partition_and_session_reset",
        "stale_gap_health_deadline_and_separate_window_reset",
        "quiet_criteria_match_delivery_across_data_and_control_work",
    )
    passed330 = 'say "VPNFLOW_PIXEL_CORE_BATCH_330_TESTS PASS"\n'
    gate331 = "".join(
        f'''grep -Fx 'test channel::pixel3631::{case} ... ok' "$cargo_log"\n'''
        for case in expected331
    )
    gate331 += f'''say "VPNFLOW_PIXEL_CORE_BATCH_331_SHA256 {manifest331}"
say "VPNFLOW_PIXEL_CORE_BATCH_331_TESTS PASS"
'''
    replace(passed330, passed330 + gate331)
    call331 = 'python3 "$preflight331" "$src"'
    if s.count(call331) != 1 or not (
        s.index(anchor331) < s.index(call331) < s.index("$cargo_ test --locked -p olc-vp8channel")
        < s.index(passed330) < s.index('say "VPNFLOW_PIXEL_CORE_BATCH_331_TESTS PASS"')
    ):
        raise SystemExit("331 native overlay/test order invalid")

# 332: preserve dwell only across verified, otherwise quiescent KCP events.
if os.environ.get("VPNFLOW_PIXEL_CORE_BATCH_332") == "1":
    if os.environ.get("VPNFLOW_PIXEL_CORE_BATCH_331") != "1":
        raise SystemExit("332 requires verified 331 stack")
    import subprocess
    preflight332 = Path(__file__).parent / "preflight_332_native.py"
    manifest332 = subprocess.check_output(
        [sys.executable, str(preflight332), "--manifest"], text=True
    ).strip().split()[-1]
    if len(manifest332) != 64 or any(c not in "0123456789abcdef" for c in manifest332):
        raise SystemExit("invalid 332 manifest")
    anchor332 = 'python3 "$preflight331" "$src"\ngit -C "$src" diff --check\n'
    install332 = '''preflight332="$candidate_dir/../preflight_332_native.py"
test "$(python3 "$preflight332" --manifest | awk '$1=="OBHODUS_332_NATIVE_MANIFEST" {print $2}')" = "DIGEST332"
python3 "$preflight332" "$src"
git -C "$src" diff --check
'''.replace("DIGEST332", manifest332)
    replace(anchor332, anchor332 + install332)
    expected332 = (
        "old_ack_keeps_dwell_only_with_unchanged_open_window",
        "duplicate_ack_uses_original_slot_and_bytes_before_resume",
        "refusal_work_loss_and_epoch_cancel_resume",
        "actual_data_malformed_mixed_or_new_delivery_evidence_restart_wait",
    )
    passed331 = 'say "VPNFLOW_PIXEL_CORE_BATCH_331_TESTS PASS"\n'
    gate332 = "".join(
        f'''grep -Fx 'test channel::pixel3632::{case} ... ok' "$cargo_log"\n'''
        for case in expected332
    )
    gate332 += f'''say "VPNFLOW_PIXEL_CORE_BATCH_332_SHA256 {manifest332}"
say "VPNFLOW_PIXEL_CORE_BATCH_332_TESTS PASS"
'''
    replace(passed331, passed331 + gate332)
    call332 = 'python3 "$preflight332" "$src"'
    if s.count(call332) != 1 or not (
        s.index(anchor332) < s.index(call332) < s.index("$cargo_ test --locked -p olc-vp8channel")
        < s.index(passed331) < s.index('say "VPNFLOW_PIXEL_CORE_BATCH_332_TESTS PASS"')
    ):
        raise SystemExit("332 native overlay/test order invalid")


# 339: backport only the three reviewed Kontur/Jitsi upstream changes after
# all existing 332 overlays. The shared sink keeps push()'s original interface;
# only Jitsi consumes the authenticated result. No MTS/VP8/KCP source patch.
if os.environ.get("VPNFLOW_KTALK339") == "1":
    if os.environ.get("VPNFLOW_PIXEL_CORE_BATCH_332") != "1":
        raise SystemExit("339 requires the tested 332 stack")
    backport339 = Path(__file__).parent / "pixel3639/ktalk-backport.json"
    digest339 = hashlib.sha256(backport339.read_bytes()).hexdigest()
    anchor339 = 'python3 "$preflight332" "$src"\ngit -C "$src" diff --check\n'
    install339 = '''patch339="$candidate_dir/../pixel3639/ktalk-backport.json"
test "$(sha256sum "$patch339" | cut -d ' ' -f 1)" = "DIGEST339"
python3 -c 'import json,sys; sys.stdout.write(json.load(open(sys.argv[1])))' "$patch339" | git -C "$src" apply --check -
python3 -c 'import json,sys; sys.stdout.write(json.load(open(sys.argv[1])))' "$patch339" | git -C "$src" apply -
git -C "$src" diff --check
'''.replace("DIGEST339", digest339)
    replace(anchor339, anchor339 + install339)
    gate339 = '''(cd "$src" && $cargo_ test --locked -p olc-jitsi --lib) 2>&1 | tee -a "$cargo_log"
grep -E '^test ([[:alnum:]_]+::)*a_wait_on_a_connection_the_session_took_down_asks_for_no_rejoin [.][.][.] ok$' "$cargo_log"
grep -E '^test ([[:alnum:]_]+::)*a_gap_whose_record_does_not_open_does_not_restart_the_session [.][.][.] ok$' "$cargo_log"
grep -E '^test ([[:alnum:]_]+::)*a_reset_after_the_handshake_counts_only_from_the_welcomes_endpoint [.][.][.] ok$' "$cargo_log"
(cd "$src" && $cargo_ test --locked -p olc-client --lib lane::tests) 2>&1 | tee -a "$cargo_log"
(cd "$src" && $cargo_ test --locked -p olc-muxconn --lib) 2>&1 | tee -a "$cargo_log"
# Official offline Go fake uses exactly the 0.17.0 pin and synthetic rooms.
# Match shipped native optimization: the CLI declares a 512 KiB worker stack;
# unoptimized reconnect futures overflowed that fixed stack in the host probe.
(cd "$src" && $cargo_ build --release --locked -p olc-client --features shaped-tls) 2>&1 | tee -a "$cargo_log"
(cd "$src" && bash olc/interop/ktalk.sh "$src/target/release/olc-client" rust) 2>&1 | tee -a "$cargo_log"
say "OBHODUS_339_KTALK_BACKPORT SHA339"
say "OBHODUS_339_KTALK_TESTS PASS"
'''.replace("SHA339", digest339)
    replace('say "OBHODUS_338_CARRIERS PASS"\n', 'say "OBHODUS_338_CARRIERS PASS"\n' + gate339)
    if not s.index('"$patch339" | git -C "$src" apply -') < s.index('$cargo_ test --locked -p olc-jitsi --lib'):
        raise SystemExit("339 patch/test order invalid")

p.write_text(s)
