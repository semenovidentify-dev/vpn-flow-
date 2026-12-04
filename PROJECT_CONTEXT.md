# VPN Flow — working context

Updated 2026-12-04. Android ARM64, target test device Pixel 10 / Android 17. Ghostlane upstream pinned to 9bde5e4c023a96cabc04d43f3a111f9c5d7b433c. UI overlays in ghostlane-ui; no changes to servers or router as part of this audit.

## Build and branch
- Installed/test reference: Optimized 53df92c, Actions run 47215653546, artifact VPNFlow-theme-arm64 (15779097713). Real LTE throughput and battery not verified by CI.
- Branch audit/lazy-settings: 0902db9 deferred subscription-related work and added standalone import tests. All four Actions successful: 47218881579, 47218881618, 47218881505, 47218881587.
- b0268cc: hide subscription controls if no subscriptions, hide inactive external-app automation in basic settings (still visible when enabled or admin mode). Only settings overlay changed. CI runs 47221936319, 47221936324, 47221936303, 47221936307 started; outcomes pending at time of writing.

## Product decisions
- Light, minimal coral #FF563F UI; stable connect-button geometry across states; lightweight glass/press effects; avoid expensive shader work. Keep UI test mechanisms out of production.
- Preserve manual key/file/QR import, app exclusion, diagnostics and essential connection options. Unused advanced options should not clutter everyday use; preserve existing enabled settings and data.
- Preserve working transport/native core/DNS/MTU/routing unless a reproducible fault and comparison justify a change. Do not equate APK/UI optimization with VPN throughput improvement.

## Audit to continue
- Verify b0268cc build, UI screenshots, smoke/regression outcomes. Inspect basic and advanced settings, active/inactive automation, no/one subscription, split tunneling and repeat import.
- Inspect startup work, flow collection scope, package-list enumeration, update checks, unnecessary composition and allocations. Measure actual startup/memory before and after.
- Service review: watchdog 15 s, wake lock refresh 30 s, timeout 120 s. Preserve these until screen-off/recovery and battery measurements justify changes. Audit cancellation and network transition races, native threads and VP8 data path separately.
- Compare real LTE throughput, latency, DNS lookup, Speedtest server selection, thermal and screen-off battery on same server/profile/network conditions; CI is not evidence of real LTE performance.
- Capture current UI screenshots and verify release APK before sharing. No private profile keys, meeting links or server credentials in repository or logs.

## Follow-up 2026-12-04
- User confirmed installed b0268cc works on device. Its four CI runs passed; APK artifact 15780909060. Permanent MTS Link room LTE-MTS-Permanent is already configured and working; continuous uptime and idle traffic not measured. Do not change server/room during Android audit.
- 3f2e237 scopes proxy, split-tunnel, home, subscription and routing state collectors to the open settings sheet; split-tunnel restart callbacks read current state directly. No core/service/transport changes. Static anchors verified, CI outcomes pending.
- Existing personal-client mode already disables periodic subscription refresh, room occupancy polling, automatic latency measurements and traffic sampling. Retain connection recovery and essential status; profile CPU/thermal impact on device before adjusting watchdog/VP8.

- 3f2e237: all four CI runs passed. ARM64 artifact 15785551927; APK extracted and SHA-256 verified against bundled manifest. APK 42536263 bytes. Not yet user-tested.
- a21e572: lazily allocate room-status HTTP client, memoize dashboard locations and background brush. Native core untouched. CI started; verify all workflows and device behavior before claiming lower heat. Startup wake lock released in generation-guarded finally; preserve existing behavior.

- User confirms 3f2e237 works on device. a21e572 all four CI runs passed. Latest change 57671bb removes Android user-facing Diagnostics row and rejects log export in personal mode, sets android:allowBackup=false. Existing internal diagnostics remain; this is not a no-logs guarantee. Android manufacturer transfer behavior may differ. No changes to tunnel or native core. CI pending. Review merged manifest, release signing/update trust, exported intent/automation and underlying logging/credential storage in next security pass; do not break manual import or working network behavior. Server logs cannot fully replace phone-side diagnostics.

- 2ed31e0: disabled and unexported AutomationReceiver in manifest, removed external control switch; deliberately drops third-party Tasker-style commands even for existing opt-ins. System quick settings tile and VPN service declarations unchanged. CI pending. Current pipeline assembles PlayDebug, verifies package and signature but not distribution-grade release signing; do not share as final public release until release signing and merged manifest verified. Review automatic import entry point, credential storage, and redaction of internal logs next. No core changes.

- 2ed31e0: button and UI checks passed, JVM/preview workflows failed: 1719 tests, 2 failed, 44 skipped. Both failures were upstream AutomationReceiverSourceTest expectations for an exported receiver. No APK published. 295a07d updates preview changed-files allowlist; 92052b0 overlays the pinned upstream test to require disabled/non-exported receiver and exactly the two remaining exported components, retaining other assertions. New CI pending. No transport/core change.

- 92052b0: all four CI workflows succeeded, APK artifact 15787776830. User requests physical removal of unused features, not hiding. 95224e8 deletes Android diagnostics screen and route, log parameters and callbacks, document export launcher and callback state; shared cross-platform export API remains guarded, internal logs and native core unchanged. Anchor and residual-reference checks passed; compilation/CI pending. APK size delta not yet measured. Next: remove disabled Android automation receiver implementation and review unused shared components, preserving safety tests and VPN recovery.

- User installed 92052b0: once reported connected with sites not loading, manual reconnect fixed it. Cause unconfirmed. Service verifyTunnel checks local SOCKS transport, not Android TUN->tun2socks path. Watchdog interval 15s, threshold 8 TX packets without RX, 3 samples, first read previously after initial delay. Candidate 92f9bc1 in separate audit/tunnel-health branch samples baseline immediately (one local JNI read, no extra network traffic), keeps existing thresholds, recovery and core intact. Not tested/merged; current CI on audit/lazy-settings has cancel-in-progress, so avoid interrupting active 95224e8 build. Next verify candidate after baseline CI, test screen-off and LTE/Wi-Fi transitions, inspect native VP8 and tun2socks CPU with device profiling; do not infer actual issue or savings without measurements.

- 95224e8: all four CI runs passed. APK artifact 15789735863, archive and APK SHA-256 verified, 42,530,407 bytes (5,452 bytes smaller than 92052b0). Delivered to user; phone testing pending. 77eb5da integrates the isolated immediate watchdog baseline candidate into audit/lazy-settings after baseline build succeeded. Native core untouched; CI and on-device stall testing pending.

## Pixel 10 optimization audit — 2026-12-04
- 77eb5da: all four CI workflows passed; ARM64 artifact 15791445731. f6f2c38 adds an APK native-library hash, 16 KiB ELF/ZIP alignment and embedded baseline profile report. Preview run 47242197538 still in progress at audit time; do not cancel.
- Source review of pinned upstream 9bde5e4: Android PlayDebug has minify and resource shrinking disabled; release enables both and uses existing ProGuard rules preserving VPN service JNI, JNA, RustCoreEngine and UniFFI. Core is ghostlane-project/xray-rust pinned b51b37cbe3cb19332cae0e3a7e1c57b81fa19546; existing core script already uses release ThinLTO, one codegen unit, strips native symbols, verifies 16 KiB alignment and cross-ABI exports. Do not remove the native atomic single-run guard; it prevents lwIP concurrent start aborts.
- Isolated experiment audit/pixel-r8 commit a25f11e571d0fe59b01caf5d9e3aed8fe0e1f1fb applies R8 + resource shrinking to PlayDebug using existing keep rules, saves mapping.txt, publishes separately named VPNFlow-r8-experiment-arm64 artifact. Baseline branch and core unchanged. Check preview run, compare APK bytes, native hashes, baseline profiles, package/signing, and test actual connect/reconnect/import/split tunneling before integrating. This is an experimental debuggable build, not a production release or measured throughput improvement.
- User now authorizes carefully scoped core changes if non-core improvements are exhausted and a specific measurable defect justifies intervention. Use separate experimental branch, pinned baseline and reproducible tests; no speculative transport, DNS, MTU, VP8 or power lock tuning. No server changes. Priority: UI/managed startup and size, network transition correctness, device profiling before native hot-path tuning.
