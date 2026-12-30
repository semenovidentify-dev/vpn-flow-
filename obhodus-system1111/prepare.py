"""Insert the isolated delta after DNS371 without replacing any shipped test."""
from pathlib import Path
import hashlib,subprocess
b=Path("upstream/scripts/build-ghostlane-core-android.sh")
assert subprocess.check_output(["git","hash-object",b],text=True).strip()=="3a3178c16499bced65393730fdbe36973bcc3c93"
sha=hashlib.sha256(Path(__file__).with_name('core.patch').read_bytes()).hexdigest()
s=b.read_text()
a='rustup toolchain install "$GHOSTLANE_CORE_TOOLCHAIN"'
assert s.count(a)==1
s=s.replace(a,'''delta="$GITHUB_WORKSPACE/candidate/obhodus-system1111/core.patch"
echo "'''+sha+'''  $delta" | sha256sum -c
git -C "$src" apply --check "$delta"
git -C "$src" apply "$delta"
test_delta="$GITHUB_WORKSPACE/candidate/obhodus-system1111/rtc-test.patch"
echo "9a3e08db1b1b32cd23160e596f1f81f3c9783eeee3e91863a9beaa86b50260c9  $test_delta" | sha256sum -c
git -C "$src" apply --check "$test_delta"
git -C "$src" apply "$test_delta"
git -C "$src" diff --check
'''+a)
a='say "VPNFLOW_PATCH_SHA256 $patch_sha"'
assert s.count(a)==1
s=s.replace(a,a+'''
(cd "$src" && $cargo_ test --locked -p olc-mtslink --lib a_failed_rejoin_takes_its_conference_back_and_a_good_one_does_not) | tee "$OUT/rejoin1111.txt"
grep -F 'a_failed_rejoin_takes_its_conference_back_and_a_good_one_does_not ... ok' "$OUT/rejoin1111.txt"
(cd "$src" && $cargo_ test --locked -p olc-client --lib socks::tests::per_connection_futures -- --nocapture) |& tee "$OUT/udp1111.txt"
grep -F 'CONN_FUTURES' "$OUT/udp1111.txt"
grep -F 'per_connection_futures ... ok' "$OUT/udp1111.txt"
for trial in 1 2 3 4 5; do
    (cd "$src" && $cargo_ test --locked -p olc-rtc --lib a_tcp_only_peer_hands_str0m_no_udp_datagram) | tee "$OUT/rtc-test-$trial.txt"
    grep -F 'a_tcp_only_peer_hands_str0m_no_udp_datagram ... ok' "$OUT/rtc-test-$trial.txt"
done
say "OBHODUS_AUDIT1111_UDP_COUNTERS PASS 5"
(cd "$src" && $cargo_ test --locked -p olc-client -p olc-net --lib audit1111_ -- --nocapture --test-threads=1) | tee "$OUT/audit1111.txt"
grep -F 'audit1111_no_resolver_only_direct_fallback_on_missing_session_or_full_stream ... ok' "$OUT/audit1111.txt"
test "$(grep -c AUDIT1111_H2 "$OUT/audit1111.txt")" = 4
grep -F 'audit1111_h1_headers_and_no_replay_after_failure ... ok' "$OUT/audit1111.txt"
say "OBHODUS_AUDIT1111 PASS '''+sha+'''"
''')
b.write_text(s)
