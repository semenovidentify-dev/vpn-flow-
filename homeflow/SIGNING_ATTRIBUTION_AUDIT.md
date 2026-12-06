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
