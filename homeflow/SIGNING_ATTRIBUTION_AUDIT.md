# Signing and permission attribution audit

2026-12-06. Baseline cf0bcc696a211fbc105fa7d99cbad50a363f3ca1. Run 47627670527 proved AppKit identity/reopen/restart, but AX and screen were denied on the runner. No cross-process grant was tested.

Findings:
1. Previous installation checks validated only static files. Add read-only Security.framework report: SecCodeCopySelf, SecCodeCheckValidity, SecCodeCopyStaticCode, SecStaticCodeCreateWithPath, SecStaticCodeCheckValidity, static CDHash/identifier/designated requirement. This checks live code validity and compares the static origin of the running code with the bundle on disk; it is not a memory hash, nor an inspection of TCC's stored decision.
2. Screen capture operations used a separate screencapture child without preflight in both user-facing paths. Add preflight to refuse before child launch when the current app has no ScreenCapture authorization. This prevents a surprising permission request from a capture action. Child-process attribution remains a distinct item to test after permission is actually granted. Add NSScreenCaptureUsageDescription to the future bundle per current Apple documentation.
3. Overlapping UI focus checks could overwrite newer permission state; ignore stale responses and surface initial failure. No automatic prompts from status reads.
4. Existing automation actions use /usr/bin/osascript as a subprocess; AX direct APIs use HomeFlow itself. Chrome's microphone is separate. Therefore a single access indicator cannot prove all actions are authorized. Do not equate an AppleScript failure with AX failure, or infer the responsible TCC identity from a bundle ID alone.
5. The remaining fact needed is the actual affected Mac's TCC attribution and decision. Apple's documented log filter is available without editing the TCC DB. Do not reset again before collecting evidence. Hosted macOS cannot see those records. Filter to Home Flow and redact unrelated personal information; no Gemini key or other secrets.

This branch is experimental and does not produce an installation archive. Existing release and other projects untouched. All permission requests require explicit user actions. No security bypass, keychain change or global reset.

References:
https://support.apple.com/en-gb/guide/deployment/dep38df53c2a/web
https://developer.apple.com/documentation/technotes/tn3127-inside-code-signing-requirements/
https://developer.apple.com/documentation/security/code-signing-services/
https://developer.apple.com/documentation/screencapturekit

## Follow-up evidence
Run 47628278403 passed live Security.framework validation: process and on-disk static CDHash matched, dynamic validity returned success, actual restart and reopen succeeded. Cross-process Finder probe remained blocked because the runner had no AX access. ScreenCapture also denied. No proof of granted cross-app control yet.

Added diagnose-installed.command, a read-only collector compatible with V22.3 and the audit branch. It checks the installed bundle, active process/port owner, local permission and identity endpoints, and bounded Home Flow-specific TCC log entries. Never prints the page or token, never modifies permissions or app data. --no-log is used for a real macOS CI smoke test; the local historical log may be incomplete or privacy-redacted. A successful CI run is not evidence that the user's grant works.

## Local signature evidence and build-time signing guard

User supplied actual installed bundle metadata on macOS 27.2.1 (26B131): ARM64, identifier media.semenov.homeflow, Signature=adhoc, TeamIdentifier absent, designated requirement exactly CDHash. No Home Flow TCC decision was supplied; the excerpt concerned unrelated processes. This establishes the version-specific signing identity on the affected Mac, not the reason for the current access refusal. Apple's TN3127 and DTS discussion explicitly describe ad hoc identity instability and TCC risk: https://developer.apple.com/documentation/technotes/tn3127-inside-code-signing-requirements/ ; https://developer.apple.com/forums/thread/751658 .

Confirmed installer defect: unconditional ad hoc re-sign of staged host would destroy a future certificate-based identity, including a valid pre-signed package. The isolated audit pipeline now signs the bundle at build time, verifies the seal and identifier before stopping old host, checks exact CDHash across copy/install, rejects tampered sealed resources even with recalculated package checksums, and refuses a replacement that does not satisfy the existing certificate-signed app's designated requirement. Existing compatible host still preserved. No new certificates, credentials, Keychain changes, global security changes or TCC reset. CI uses ad hoc test signature only; actual Developer ID signing path requires a legitimate supplied signing identity and separate verification. No notarization claim and no proof of retained user grants. No delivery artifact. Prior rollback, positive migration, repeat, restart and voice regression stay in the workflow.

Run 47641033474 passed both jobs, including tampered resource rejection before stopping old host, exact build-time CDHash, rollback, migration, repeat install and restart. User asked for a diagnostic candidate rather than production delivery. New explicit report aggregates OS build, AppKit identity, code-signature state, permission state, real Finder probe, and bounded redacted TCC metadata (roles/services only; no raw messages or credentials; no upload). UI regression added. Legacy key migration from identified old bundles now occurs before launch, not after. Keys remain outside signed bundle and permanent key is not overwritten. Test-only archive generated after successful macOS steps, includes read-only diagnostic script, no user data or keys. Overall CI and local AX/ScreenCapture must be evaluated separately; no claim that TCC is fixed. No permanent deletion or reset.
