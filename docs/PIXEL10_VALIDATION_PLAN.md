# VPN Flow — Pixel 10 validation and next-stage engineering plan

2026-12-04. Candidate 7: Actions 47310336954, source 7b83331, trigger 080c697. Do not accumulate more tunnel changes before a real-device comparison. No server changes.

## 1. Gate: real LTE and lifecycle test
- Compare latest phone-tested R8 a25f11e vs candidate 7, same Pixel 10 / Android 17, same room, operator, location and comparable thermal state. Preserve profile before uninstalling; certificates have differed on each build.
- Record APK SHA-256, signer SHA-256, build commit, OS and network. Keep credentials/room links out of reports.
- Ten independent connect attempts each, distinguish first successful page request from UI Connected. Record failures separately, median and range of startup/transport/verify durations from VPNFlowTiming. Do not discard failed attempts.
- Check reconnect, notification/QS branding, settings and clipboard import, network handover, screen-off recovery. No claims that automated JVM tests exercise actual LTE.
- Use identical payload/endpoint and repeated throughput/RTT tests; no traffic-generating tests during idle power trial.

## 2. Tensor G5 and energy
- Existing ARM64 core SHA256 e017ee6c6cbe036d443e09990d5fdbfc5aa0e1b088945e7f174abab63545c2e4; ELF and ZIP 16 KiB verified for earlier candidate. Check candidate 7 too. Shared Rust Tokio default worker range 2–6, 512 KiB stack, blocking pool cap 4; parked threads do not establish energy drain.
- First measure: use host tools/pixel10_profile.py for PSS/RSS, recent process CPU, thermal status and UI counters. Perfetto/Android Performance Analyzer for runnable time, frequency, thread scheduling and wakeups; no forced affinity, no forced refresh rate.
- Separate comparable unplugged screen-off trials (e.g. 60 minutes each, repeat with same network/temperature) without repeated ADB sampling, which can perturb suspend. Report battery change, connectivity after wake, and confounders. Compare VPN off and connected idle.
- Only if traces identify actual contention or wakeups, isolate an Android runtime worker-count experiment with identical core features and benchmarks. Keep native transport, DNS, MTU and VP8 untouched absent a measured defect.
- Reference: https://developer.android.com/topic/performance/tracing/ and https://developer.android.com/android-performance-analyzer/analyze/thread-sched

## 3. Cold start / ART
- Current PlayDebug is R8-shrunk but debuggable; earlier APK audit found no assets/dexopt/baseline.prof. This is not a representative release benchmark.
- Add a dedicated non-debuggable profileable test variant with separate package/signing policy; confirm upstream AGP 9 compatibility before adding Macrobenchmark/Baseline Profile Gradle modules. Preserve Play flavor restrictions and core packaging.
- Generate profiles on unminified non-debuggable generation variant using launch, main view, settings navigation; no real room credentials in instrumented tests. Consume profile in minified candidate; verify profileinstaller/dependency and baseline.prof presence.
- A/B same non-debuggable build with compilation mode None vs Partial(require baseline profile); measure StartupTimingMetric cold TTID/TTFD where supported, frame timing/jank, repeated runs. Distinguish application cold start from network connection latency.
- Reference: https://developer.android.com/topic/performance/baselineprofiles/overview and https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview

## 4. Stable APK updates (priority before repeated device tests)
- Pinned upstream androidApp/build.gradle.kts already consumes root keystore.properties (storeFile, storePassword, keyAlias, keyPassword) and applies signingConfigs.release to debug if configured. Existing preview has no such setup, hardcodes versionCode=100514 and versionName=1.0.514; signer varies by runner.
- Owner generates a dedicated VPN Flow signing key offline, backs up securely. Do not reuse upstream signing key; do not generate or commit keys/passwords in repository/chat or caches. Configure private CI secret-backed signing in a reviewed workflow, or sign locally. Connector availability for secrets must be checked before promising remote provisioning.
- If CI signs, use ephemeral files with restrictive permissions, no shell tracing/secret output, no secret-bearing paths in artifacts/cache; restrict workflow/ref permissions. Verify expected public certificate SHA-256 and fail closed if missing/mismatch; retain package org.proofkit.app.vpnflowtheme. Use increasing versionCode (e.g. persisted counter or verified run number offset), separate human-readable version and commit. Don't publish untrusted debug-signed artifacts as release.
- Verify install/update sequence A -> B with same cert, increasing version and retained profile; one migration from old random debug certificate may require uninstall and reimport. Never claim data retention across mismatched keys.
- Reference: https://developer.android.com/studio/publish/app-signing and https://developer.android.com/tools/apksigner

## 5. Final UI and usability
- Pixel screenshots: disconnected, connecting, connected, settings, add profile, QS tile. Preserve white/coral #FF563F and button geometry. Check first tap, press effect, finite success animation, no persistent animation when idle; inspect frame timing rather than adding decorative effects.
- Verify settings remain responsive on open/close; clipboard import, server selection, error state and system tile. Confirm existing tile refresh and newly added tile. User-facing diagnostics remain removed; no additional production telemetry.
- Release gates: all CI green, exact package/version, signer and APK SHA-256, native alignment and hashes, real Pixel smoke test, no regression in initial connection or screen-off recovery. Roll back to known good candidate if worse.
