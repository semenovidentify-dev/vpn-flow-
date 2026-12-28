# 36.0 AWG lab, based on verified Android source + DNS 35.7.2
The production/main and 35.7.2 branches remain unchanged.
- 35.7.2 CI 52286041381 / 8c600ac0d396973c8ef6fd75b598dd1a7dcef1cb; signed APK artifact 18048611181; native artifact 18047468023 SHA 076767ce8569c4b47cdf7df8fd1f9f264cec4151ac990afc616cbd344602708f; exact ghostlane core SHA ee1b0f6fb0a6f0b08439f9cd70f5d4fb55f615a315ec364b6723909a3888df55.
- Android source identity validated against exact 35.7.1, with owner-bound YouTube enable and truthful readiness status patch.
- AWG parser and Go engine pinned at v3.1.20260814; official tag commits and module checksums pinned in upstream-pin.json. Native loopback TCP/UDP and authentication/protection proven. 
- Native Android proof artifact 18047239202 (run 52290277671) includes received tunneled bytes counter and 16KiB ABI checks.
- Shared routing follows the existing Rust front and existing app TUN configuration. Real Android endpoint binding, handover, profile encryption persistence, performance/battery and actual service networking still require device verification.
- Wi-Fi AWG and LTE RTC are explicit controls; no second VpnService, no new always-on mechanism. Unknown direct-route classification must not bypass policy. 
- Local YouTube route is intentionally held while AWG runs; combined-route native credential and classifier contract is not yet proven. Do not claim functionality or attempt to weaken unknown-UID policy.
- Manual upstream version check is not an update installer. A future stable signing key and CI verification pipeline must produce a trusted APK. No downloading arbitrary shared libraries to a running device.
- The lab APK has a separate package ID and temporary signing key, never replace known stable installs. 
