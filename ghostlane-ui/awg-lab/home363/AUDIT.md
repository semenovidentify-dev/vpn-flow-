# Obhodus 36.0.3 AWG RC — UX and safety pass

Baseline: verified 36.0.2 commit 6cdbba7d30e81c68b806d0485d7aa446c4ef5ecb, run 52331535086, artifact 18065822238. Existing 35.7.2 DNS core and verified AWG native module retained. Main, stable APKs, signing secrets and public catalog are untouched.

## Reviewed and changed
- LTE/Wi‑Fi home actions: clear filled Obhodus lime CTA, a real Material button (48dp), route-specific accessibility labels, explicit status. Large font/compact layout stacks. Russian and English resources. Existing localized Russian hero retained.
- Home permission flow: save the pending route choice through activity recreation.
- AWG settings: empty profile CTA instead of disabled connect button; supported single-peer AWG profile copy; same underlying actions.
- Network loss: invalidate previously proven AWG Active on Connecting/Reconnecting/Error. Only successful remote probe publishes new active state; no extra polling or fallback connection.
- YouTube: render existing truthful visible mode rather than hide active/waiting/fallback. No claim of verified absence of ads.
- Deep UI: journal redaction/export warning, large-font detail header and Russian bypass chips, clearer split tunneling labels and auto-LTE scope.
- Update: separate prepare and explicit OS install; cancellation propagation, ready-state cleanup and age-based stale payload prune (no background work), signed current/older versions distinguish. Bind catalog and download to same existing proxy, refuse changed transport. Reject same-tag changed pins and Go rollback; extend contract tests.

## Review and non-goals
- Reviewed service selection/ownership, native route/authentication, encrypted profile storage, updater verification/CI. No speculative native changes. Build gate compares all ten native libraries with 36.0.2 and 36.0.1.
- Actual Android x86 UI render only; synthetic nonworking localhost profile; never connect real endpoints. ARM64 APK signed with disposable RC cert. No proof on Pixel, mobile radio, real playback, speed, heat or battery.
- Persistent encrypted owner RC signer exists but not provisioned. Do not start auth from this branch. Before autonomous builds migrate reviewed watcher/reusable candidate from 36.0.1 to this exact verified source and make owner-signed version monotonic; confirm first same-signer APK and catalog, then enable automatic signer variable. Current 14-day catalog expiry requires private delivery/catalog refresh even when no upstream tag changes. Do not publish private APKs or embed account tokens. Existing independent disposable RCs cannot be updated in place with a new cert.
