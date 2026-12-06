# External TCC cases and direct IPC audit

2026-12-06. Baseline 3ef9ebb6aedda6e7ba37ab5b11a838c43fb8aeaa. CI 47628905871 passed the actual installed diagnostic, AppKit reopen, restart and code validity. Previous CI did not attempt Finder IPC because trust was false. It did not prove cross-app failure or success.

Comparable reports:
- Apple TN3127 states the default designated requirement of ad-hoc code is tied to its exact version. This explains permission loss between builds, but does not establish why a newly granted V22.3 still fails on the affected Mac. https://developer.apple.com/documentation/technotes/tn3127-inside-code-signing-requirements/
- Hammerspoon FAQ documents manual Accessibility permission and removal/re-addition/reset for inconsistent permissions; its issue 3301 reports inconsistent Accessibility behavior. https://www.hammerspoon.org/faq/ ; https://github.com/Hammerspoon/hammerspoon/issues/3301
- Rectangle README recommends disable then remove its entry, then add again; debug builds use a separate bundle ID, not production permissions. https://github.com/rxhanson/Rectangle/blob/main/README.md
- Parley issue 75 reports an enabled toggle with AXIsProcessTrusted false after ad-hoc updates, tied to changed CDHash. https://github.com/pathorsAI/parley/issues/75
- Espanso issue 2813 reports permission-status discrepancy on macOS 27. This is an issue report, not a confirmed Apple root cause and not evidence that the user's Mac runs that OS. https://github.com/espanso/espanso/issues/2813
- Apple explicitly says AX prompt is asynchronous; current process state may be queried independently. https://developer.apple.com/documentation/applicationservices/1459186-axisprocesstrustedwithoptions
- Apple TCC AttributionChain logging guidance: https://support.apple.com/guide/deployment/privacy-preferences-policy-control-payload-dep38df53c2a/web

Changes under test:
1. Only in the explicitly invoked diagnostic, execute a single read-only AXWindows count query to exact Finder PID even if the passive trust status is false, and report actual AXError separately, with trust before and after. No action, content reading, permission prompt, escalation, or change to production authorization gates. If Finder is unavailable report not tested. If the OS denies, report denied rather than claim success. This is not a TCC bypass.
2. Remove JXA subprocess for NSWorkspace frontmost PID and ps for application name from the direct AX path. Use NSWorkspace and NSRunningApplication directly in the actual AppKit process. This reduces process attribution ambiguity and unnecessary subprocess startup. Non-CGO fallback refuses to guess.
3. No new release or permission resets. Do not prescribe repeated repairs without actual evidence. Need the affected Mac's OS build, active process/path, current signing requirement and filtered TCC log to distinguish stale grant, wrong attribution, and OS-specific behavior.
