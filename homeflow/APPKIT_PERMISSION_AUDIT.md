# AppKit lifecycle and permission root cause audit

V22.3 still fails to obtain permissions on the user's actual Mac despite successful migration, TCC reset, and restart on hosted macOS. This refutes the claim that the preceding release was ready. The cause of the continuing refusal is not confirmed.

## Concrete evidence
- Prior Home Flow starts a Go HTTP server and exits after it stops. LSUIElement is present but no NSApplication or AppKit event loop handles the LaunchServices reopen event. The existing `open App.app` instruction can do nothing visible when that process is already running.
- AXIsProcessTrusted and CGPreflightScreenCaptureAccess are now direct Apple SDK calls from Home Flow; denied is not an invented UI state. Direct checking does not prove which app identity TCC actually used.
- V22.3 buttons only open settings. Previous versions combined async permission requests with opening settings, producing conflicting windows. Do not combine them again.
- Apple TN3127 documents that ad-hoc code identity is tied to a specific build. Changing the Go/ObjC/Swift language does not fix that.
- Apple recommends reviewing TCC AttributionChain logs to identify the responsible binary. This must be investigated on the user's actual Mac before assuming a fresh signature or reset fixes it. A hosted runner cannot reproduce the user's TCC records.

## Isolated change under test
Use a real AppKit NSApplication on the original process main thread, with an accessory menu bar item, native open/reopen/quit events and graceful lifecycle. Keep the existing browser voice engine and local HTTP boundary. Read NSBundle and NSRunningApplication identity in diagnostics. Test actual second LaunchServices open and require the same PID. Test process restart separately. No permission grants, no automatic prompts, no database access or global security changes.

This is an experimental branch only: no release artifact, no upgrade protocol change yet. Do not install it over production V22.3. Interactive Accessibility and ScreenCapture remain unverified.

## Read-only evidence on affected Mac (optional; do not ask user to repeatedly reproduce failure)
Inspect only current app identity, actual current-process permission state, and matching TCC log records. Apple support guidance:
https://support.apple.com/guide/deployment/privacy-preferences-policy-control-payload-dep38df53c2a/web
https://developer.apple.com/documentation/applicationservices/1460720-axisprocesstrusted
https://developer.apple.com/documentation/applicationservices/1459186-axisprocesstrustedwithoptions
https://developer.apple.com/documentation/technotes/tn3127-inside-code-signing-requirements/
https://developer.apple.com/documentation/appkit/nsapplication
Do not read or modify the protected TCC database, collect unrelated logs, ask for broad Terminal permissions, or expose Gemini keys. Do not deliver a build as verified while a key user-facing test is failing.
