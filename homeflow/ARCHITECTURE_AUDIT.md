# Home Flow — architecture audit (2026-12-06)

## Verified evidence
- V22 host is a Go process with LSUIElement, a loopback HTTP server, Chrome UI and purego calls to Apple frameworks. It does not initialize NSApplication.
- V20 native AX initially reported -25211, then after granting access -25204; screenshot subsequently passed. V21 replacement with ad-hoc signature lost AX and screen permission. V22 user reports AX still unconfirmed after setup. Exact cause of V22 denial is unverified.
- Apple's TN3127 states an ad-hoc designated requirement is tied to a specific version of code. Stable bundle path is insufficient. Swift and Python do not remove TCC requirements.
- AXIsProcessTrustedWithOptions prompts asynchronously; a prompt is not a grant. A running process may need a restart. Separate live functional tests from permission status.
- V22 CI is Linux + headless Chromium with mocked permission responses. It is not a macOS GUI or TCC validation.
- Current UI wizard is nested under Settings and does not offer a clearly described restart path. The V22.1 UI-only patch corrects this without changing the existing signed host.

## Architecture decision
Prefer a native Swift/AppKit or SwiftUI app with a stable, narrow native executor, AVFoundation audio, Speech or a local wake detector, existing Gemini Live protocol, separate durable storage and updateable dialogue/UI logic. Keep existing working Go integrations behind a documented narrow boundary until parity tests pass. Do not wholesale rewrite the functioning voice session. Python would add interpreter/packaging complexity without solving signing. No paid API requirement; free tier quota and regional availability still apply.

## Risks and gates
1. Build on a real macOS arm64 runner; compile and run a minimal native API probe before migrating. Runner results do not prove TCC permissions on user's Mac.
2. First-run native onboarding: show actual current-process permissions, request individually, recheck after return, explain denied versus unknown and restart only when needed. Never disable TCC/SIP or auto-reset permissions.
3. Prove real AX read + unique control press, screen capture, and mic capture independently of Gemini; then reproduce ChatGPT read aloud. No arbitrary coordinate clicks or claims of success without verification.
4. Verify Russian wake phrase availability locally via supportsOnDeviceRecognition; if unavailable use a tested alternative. Verify audio formats, interruptions, reconnect, complete first utterance, latency and resource usage. Do not assume WKWebView or native Speech will reproduce Chrome behavior.
5. Keep existing keys/settings local. Pin identity or keep native host unchanged for compatible UI-only updates; native updates may need fresh user permission. Validate compatibility and rollback.
6. Only package a candidate after compile, static analysis, regression checks, actual platform smoke and review. Clearly label unverified interactive tests. Do not send successive speculative releases to the user.

References: Apple TN3127 https://developer.apple.com/documentation/technotes/tn3127-inside-code-signing-requirements ; AX trust https://developer.apple.com/documentation/applicationservices/1459186-axisprocesstrustedwithoptions ; AppKit https://developer.apple.com/documentation/appkit/nsapplication ; Speech https://developer.apple.com/documentation/speech/sfspeechrecognizer/supportsondevicerecognition ; WebKit https://developer.apple.com/documentation/webkit/wkuidelegate ; PyInstaller https://pyinstaller.org/en/latest/feature-notes.html
