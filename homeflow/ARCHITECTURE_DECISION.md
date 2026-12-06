# Home Flow — revised architecture decision, 2026-12-06

Status: retain browser-based voice engine now; no full Swift/Python rewrite approved by technical evidence. Supersedes the preference for immediate native migration in ARCHITECTURE_AUDIT.md. No production code change.

## Evidence
- V22 host protocol 22.1 and separate UI are already implemented; V22.1 UI-only patch passed Go, Go vet, voice regression, real Chromium mocked UI tests and ZIP integrity (run 47620256101, artifact 15975401252).
- macOS probe job 145989505051 on that same run reported AX trust true, screen permission true, microphone authorization 3, Russian on-device Speech supported false, AXFocusedApplication -25204, NSWorkspace frontmost app available true. Runner state is not a GUI functional test or a prediction for the user's Mac.
- User's V20 tests confirmed actual Chrome JS and mic, then screen capture after permission confirmation; AX changed from -25211 to -25204. V21 replacement lost trust again. V22 user reports AX still unconfirmed.
- index.html explicitly sets SpeechRecognition.processLocally=true, uses ru-RU language availability/install and Chrome microphone, existing Live duplex, interruption, wake and reconnect. Do not assume WKWebView or native Speech is drop-in.
- Go's AX uses purego system APIs; stage-specific errors exist, but broad inspection ignores some attribute failures and scans up to 1400 nodes. Prioritize a small known cross-process target and PID/window-based probes rather than increasing global timeouts.
- Browser can be throttled while hidden. App-mode window is a presentation option, not proof of reliable background wake. Test minimization, long idle, monitor off, no duplicate mic sessions and Chrome automation compatibility before adopting.
- External UI loads with a local hash and mode checks, but the hash shipped with the update checks integrity, not publisher authenticity. UI receives local bridge token and Gemini key. Do not expose loopback service on LAN; preserve Origin/Host/token checks; consider short-lived credentials and authenticated release manifest in future. No model-selected arbitrary execution, unrestricted clicks or screen transmission.
- Apple TN3127: ad-hoc signature identity tied to specific code; no language or browser UI solves TCC. Keep the approved native host unchanged for compatible UI releases; native backend replacements may need permission again.

## Decision
1. Keep V22/22.1 Chrome voice engine and existing Gemini model, state and integrations. Do not add a second model or paid service.
2. First-run onboarding UI patch is separate and verified against mocked browser responses. Do not claim real TCC fix. No new installation is necessary solely to compare architectures.
3. Next native experiment is an isolated narrow executor diagnostic, not a second full assistant. Compare direct Swift AX vs existing Go against the same simple test window, permission state and action acknowledgement on actual macOS. No shared production keys, no automatic permission resets. Runner cannot validate the user's permissions.
4. Only if Swift proves materially better migrate the native executor, then optionally a standalone UI/menu bar and eventually audio/wake. Preserve rollback and stable signed host. If Go works after direct diagnosis, retain Go.
5. For product-like presentation, test Chrome app-mode with the existing origin and profile; avoid extra Chromium distribution (Electron), a new runtime (Python) or immediate WKWebView replacement. Do not claim app-mode removes Chrome dependency.
6. Measure p50/p95 wake-to-listening, first audio, tool latency, idle CPU/RAM, long-idle reconnection, background wake, and complete initial utterances before changing architecture. No made-up performance estimates. Do not make user repeatedly install speculative builds.

## Release gate
Audit -> small scoped change -> native platform compilation/appropriate runtime test -> existing voice regression -> UI screenshots and review -> package verification -> explicit outstanding physical Mac tests. Separate permission status, functional result and UI feedback. No broad TCC/SIP changes or keychain reset. No repeated cert experiments on user.

References:
https://developer.apple.com/documentation/technotes/tn3127-inside-code-signing-requirements/
https://developer.apple.com/documentation/applicationservices/axuielement_h
https://developer.apple.com/documentation/speech/sfspeechrecognizer/supportsondevicerecognition
https://developer.chrome.com/blog/timer-throttling-in-chrome-88
https://developer.chrome.com/blog/freezing-on-energy-saver
https://github.com/semenovidentify-dev/vpn-flow-/actions/runs/47620256101
