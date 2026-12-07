# V34 / Pixel 10 / Tensor G5 / MTS Link review — 2026-12-07

Scope: installed V34 8029402629811d7c5d5d676cc499a877dae1e42f; upstream Rust b51b37cbe3cb19332cae0e3a7e1c57b81fa19546; Android 9bde5e4c023a96cabc04d43f3a111f9c5d7b433c. Static audit + host CI, no physical device trace or live SFU capture. No change to production, configuration, server or APK.

## Pixel / Tensor
Google confirms TSMC 3nm; independent hardware reporting identifies 1 Cortex-X4 (3.78 GHz), 5 A725 (3.05 GHz), 2 A520 (2.25 GHz), separate Exynos 5400 family modem. Do not equate CPU usage with radio energy; no forced affinity/frequency, no TPU/GPU offload for byte framing. Native shipped release profile thin LTO, codegen-units=1, BoringSSL feature and 16KiB page alignment already present. No global target-cpu specialization found in pinned builder. ARM64 includes NEON; optional extensions require runtime feature checks; only consider specialization after native hotspots and actual hardware features are measured. Baseline Profile targets ART, not Rust.

Runtime Profile::for_target chooses iOS phone (1 worker, 2s blocking keepalive) vs host (2–6 workers, 10s; four blocking threads; 512KiB stack); explicit configure can override before initialization. Exact Pixel runtime profile not observed. Work owns runtime, writer timer and outbound retry. Keep foreground VPN lifecycle and essential network activity intact.

## MTS Link
Provider publicly describes BWE/TWCC for its conferencing clients; this is not evidence that a custom Rust client obeys the same congestion controller or any particular throughput promise. Pinned session.rs tune registers VP9 PT98, RTX PT99 and transport feedback. VP9 bytes are framed, not real-time video encode/decode; hardware codec/TPU not warranted. The credential-selected ICE mode is distinct from browser application ICE. ice_mode(None) returns UDP, but auth and session docs specify client-side default hint TCP; actual mode depends on credentials. Do not confuse these statements or infer actual selected transport from browser timeout. No transport changes proposed here.

Incoming path: peer read_socket copies data before try_send (full queue allocation waste, UDP only); MTS Readers routes by SSRC, max 9, rejects oversize >2048 before copy; TrackReader reorder window 256, gap age 300ms evaluated on incoming packets, assembler retains normal buffer. session sink calls held_bytes after each packet, summing all readers' retained buffer capacities. Potential CPU overhead during reordering, but no measured hotspot. Do not weaken memory caps, alter gap policy or remove metrics without controlled tests. V34.1 duplicate reuse and in-order deque bypass pass jointly with V34's mixed-admission fixture: 102 MTS + 61 VP8 unit + 9 integration tests = 172 (CI 47880646503). No energy claim. Future candidates should first measure receive CPU and allocations under ordered/reordered traffic; leave outgoing retry to Work. UDP full-queue optimization is low priority until actual ICE mode and queue pressure are observed.

## Device test gates
Use existing tools/pixel10_background.pbtxt and tools/pixel10_profile.py. Perfetto sched/wakeup/frequency/idle/power rails; simpleperf with matching unstripped symbols if profileable. CPU time by app thread and hardware rail deltas when available, system-wide rails not per-app attribution. Capture screen-off idle and identical completed transfer on Wi-Fi and LTE separately; three repeats, same location/signal/temperature, no charging during energy trials, separate short diagnostic trace. Compare CPU seconds and energy per completed MiB, p95 latency, reconnects, temperature delta; no unsupported numeric gain target. Keep V34 until actual device evidence warrants a new APK.

Sources:
- https://blog.google/products-and-platforms/devices/pixel/tensor-g5-pixel-10/
- https://www.androidauthority.com/google-tensor-g5-benchmarks-3590355/
- https://www.computerbase.de/artikel/smartphones/google-pixel-10-pro-xl-test.93971/seite-2
- https://developer.android.com/develop/connectivity/network-ops/network-access-optimization
- https://developer.android.com/ndk/guides/cpu-arm-neon
- https://developer.android.com/topic/performance/baselineprofiles/overview
- https://perfetto.dev/docs/data-sources/battery-counters
- https://perfetto.dev/docs/data-sources/cpu-freq
- https://help.mts-link.ru/article/26602
- https://help.mts-link.ru/article/19297
- https://github.com/semenovidentify-dev/vpn-flow-/actions/runs/47880646503
