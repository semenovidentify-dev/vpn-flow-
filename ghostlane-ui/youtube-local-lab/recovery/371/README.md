# Obhodus 35.7.2 YT DNS candidate

Baseline: 35.7.1 YT package build 100540, app commit 0d953d633a6236e828f50b77e6cf0952eb0e7b6f, run 52282578189. The new candidate is a separately installed ARM64 build 100541, package suffix 3572yt. No production publication, signing key or server configuration changes.

## Source and rationale

Ghostlane 1.0.557 (27 Dec 2026) pins core `d402ec1204f0`: see [release](https://github.com/ghostlane-project/ghostlane/releases/tag/v1.0.557) and [five recent core commits](https://github.com/ghostlane-project/xray-rust/compare/cb3d77b4...d402ec1204f0).
Their room resolver handles SERVFAIL/REFUSED and selects a working configured server. Their broad rewrite also races DNS servers on timeouts. We retain our exact 3c1e17bc baseline and 343 partial-family fix; do **not** substitute the full new resolver or the new generic Xray DNS path.

The reviewed defect: pinned `olc-net/src/resolver.rs` treats every reply as an answer to the preferred resolver and the existing second address lookup attempt goes to that same server even after an explicit SERVFAIL or REFUSED. The direct UDP exchange similarly returns the first refusal. This candidate follows the upstream intent narrowly:
- only A/AAAA IN request with matching transaction ID/one wire question and valid DNS response can trigger alternate handling;
- existing second lookup attempt goes to one alternate; the direct exchange tries at most one reachable existing alternate, within the original 1.5-second budget;
- SERVFAIL does not change preferred server for unrelated names; REFUSED can change it only after a validated alternate answer;
- NXDOMAIN, malformed, unsupported question types, normal responses retain original behavior; no new DNS server, server config, carrier, periodic task, parallel race or wake lock.
- Existing custom IPv4/IPv6 result preservation, DNS allocation optimizations, remaining RTC/KCP/VP9 code, 368 cancellation/stale receiver fixes, and effective Android 35.7.1 source remain pinned.

## Test and release gates

The workflow checks the exact effective resolver against pristine pinned source plus exact existing 343 overlay/tests. Full prior native gating remains enabled. Seven loopback fixtures assert recovery, healthy-path request count, bounded deadline, cancellation, invalid alternate and no retries for NXDOMAIN/non-address. A 100-pair loopback timing sample reports p50/p95 while requiring exactly one healthy datagram per call and zero fallback requests; it is not an end-to-end network speed or Pixel battery result.

Android source and previous APK/digests are pinned; CI reruns prior JVM, packaging and JNI checks, confirms only libghostlane_core.so changed (eight others unchanged) and checks native exported symbols. LTE-only mode and Wi-Fi interoperability must still be verified on a real Pixel with Amnezia, as must DNS reliability and heat/battery during real YouTube and RTC network sessions.

## Additional performance/cleanup scope

No new throughput inference is justified merely by DNS failover. The recent published core delta is mostly DNS. Do not mix generic newer Xray transports, core ABI, or aggressive multi-resolver racing into this candidate. After candidate validation, inventory unnecessary work and duplicate helpers in exact effective code; do not delete dormant compatibility/protection code just because an ordinary startup did not call it. Any further speed/latency/cleanup change requires its own reproducible A/B evidence and scoped regression tests. No physical battery or throughput gain is claimed.

