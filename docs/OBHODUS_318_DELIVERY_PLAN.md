# Obhodus 318 → validated beta → RC1: finite delivery plan

Owner instruction 11 December: stop endless source-only micro-optimization; ship a working, tested product. Baseline 317, run 48655680459 success, app af7906105bc820cf02f3fb4ec23fa5b8431cb02b, native 315. Reference 305 (5ced76afcaaafa4b6866ae528b528b58afb853f2) subjectively cooler; no controlled measurement yet. Current source 223d51021bcdd4ff8f4f53ba3233fed3729edaf5. Existing authorization to build 318 applies. No public release.

## M1 — Freeze scope (decision made)
318 laboratory APK: app batch 317 unchanged; native 315 stack + only 3612 (avoid repeated idle-reservation qualification). Keep 250ms quiet policy, two workers, all deadlines, crypto/routing, UI, server and FFI. 3612 is a conservative isolated candidate with prior exact anchor replay and synthetic equivalence model, NOT yet Rust-tested or a proven power improvement. Do not mix 3611, 3607 (unmeasured receive-path trade-offs), 3609/3610 (network snapshot/observation changes), or 3601/3605/3606 (unresolved lifecycle side effects). No blanket rollback to 305 because later security and recovery changes matter. 318 is a controlled comparison, not RC.

## M2 — Real integration and CI (next gate)
Wire 3612 into actual native builder after 315; hash selected candidate into generated builder and workflow cache; require exact native test success, full existing suites, full tree preflight, strict diff scope, mandatory JVM report identities, independent APK ELF/CRC gate. Keep app_batch=317 and version_name=35.6.318; native_batch=318. Use unique CI run number versionCode. Run one owner-approved build after checking branch lease and no active CI. If CI fails, fix the actual failure, not unrelated code; retry same version only. If 3612 fails semantics or cannot be integrated without expanding scope, drop it, record reason, and use an explicitly reviewed controlled alternative. Do not bypass tests or report success before CI and APK verification. Source review here is not compilation.

## M3 — Real device A/B
Pixel 10, and Pixel 9 only if available. Compare VPN-off / 305 / 317 / 318 separately on Wi-Fi and LTE; same video, fixed resolution, brightness, ambient and initial battery temperature, duration 15–20 min, three repeats where practical. Measure initial/end/max battery temperature, charge counter delta per minute and per useful MB, CPU time/Perfetto, transferred bytes, playback interruptions, throughput and p95 request latency. Record radio signal and reconnects. Also 10 min screen-off idle. Do not force clocks or affinity. Compare medians, note noise; if charge counter unavailable say so. No claim of heat reduction from synthetic operation counts.

## M4 — Functional beta acceptance
Test connect/disconnect/cancel, Wi-Fi↔LTE, loss and restoration, screen-off/resume, YouTube/browser/Telegram, DNS/IPv4/IPv6, direct rules/split tunneling, LAN and kill-switch/leak protection. Require no new failures, no unexplained disconnects in 48–72h ordinary use, no meaningful throughput/latency regression, and no energy/thermal regression at equal load. Until physical evidence, beta only. If heat persists, profile actual hot path and bisect 306–315 groups, starting with controlled adaptive-idle comparison; do not make multiple unrelated changes. If user cannot test, stop producing arbitrary patches and prepare reproducible host measurements and one justified experiment only.

## M5 — RC1
Freeze features; only fix reproduced defects. Full regression/ABI/package/signature/16KiB verification, installation/update path, stable device acceptance. Temporary signing may require uninstall; final release signing and publication require separate permission. Keep 305/317 available. Subsequent 319+ source-only unless authorized. Hourly task follows first unfinished milestone, no repeated reports or speculative commits. If waiting for device feedback, clearly report the blocker once and avoid endless model iterations.

## Current limitations
Local Rust toolchain unavailable. Actual native and Android tests are CI work, not claimed executed here. The selected optimization can have negligible real-world impact; selection is for isolation and testability, not a promise of thermal improvement. All experimental candidates remain preserved, not installed.

## External audit and CI retry
See docs/OBHODUS_318_EXTERNAL_THERMAL_AUDIT.md. Implement fixed 10-minute Perfetto configuration now; retain physical comparison stage and freeze runtime scope. CI 165 proved full 3612 source preflight but failed two unused reference helpers under -D warnings. Restrict both to cfg(test), preserving old and new equivalence tests. Retry same 318. No other external proposal is sufficiently verified to add to this APK.
