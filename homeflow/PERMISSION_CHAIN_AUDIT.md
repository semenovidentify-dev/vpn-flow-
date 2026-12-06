# Permission-chain audit, 2026-12-06

Scope: installer, app lifecycle, permission endpoints, AppleScript launch, AX bridge, diagnostics, screen capture, permission UI. Not a complete audit of unrelated music/voice/search integrations.

Confirmed: AppKit test run 47627148668 passed actual LaunchServices reopen, correct NSBundle/NSRunningApplication identity and process restart, but actual app reports denied for AX and screen on runner. This is not a successful cross-app operation.

Defect: previous combined control diagnostic opened Chrome, ran AppleScript (which can prompt for Automation) before inspecting frontmost window, then tried another AppleScript fallback on AX failure. This conflates independent privileges and can change the active window during the test. Remove both AppleScript calls from the AX test. Return skipped rather than attempt actions when native trust is absent.

Add an independent direct Apple SDK Finder IPC probe: exact Finder bundle identifier and PID, read only AXWindows count, no screen content or filenames. If AX trust is absent it performs no cross-process call. Native status menu has separate user-triggered Apple SDK requests; never open a settings pane at the same time. Browser setup still opens settings explicitly; no automatic prompts. Apple documents asynchronous AX prompts, Screen Recording restart and TCC AttributionChain logging. 

Unresolved: user Mac's actual TCC attribution and reasons for denied trust remain unknown; inspect filtered logs if required, never reset system-wide. Runner lacks AX grants; denied result is an honest blocked test. Do not treat this branch as release-ready or install over production. Source is based on existing voice engine and does not change it.

References:
https://developer.apple.com/documentation/applicationservices/1459186-axisprocesstrustedwithoptions
https://developer.apple.com/documentation/screencapturekit/capturing-screen-content-in-macos
https://support.apple.com/guide/deployment/privacy-preferences-policy-control-payload-dep38df53c2a/web
