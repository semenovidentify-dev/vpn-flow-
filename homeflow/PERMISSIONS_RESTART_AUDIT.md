# Release audit — no release candidate distributed

## Observed V22.2 evidence
Run 47623717869 confirms a real signed app launch and reinstall in a macOS ARM64 runner, archival of two synthetic old bundles and preservation of CDHash. It invokes the launcher via Bash, not Finder. Chromium permission states and voice audio are simulated. The run does not exercise user interaction with TCC windows. AXFocusedApplication returned -25204 despite trust being true on the runner. A green build therefore did not establish interactive accessibility.

## Corrections under test
- Remove double opening: the Accessibility and screen buttons copy the installed bundle path and open exactly one settings pane, without invoking the asynchronous native request API. Read-only state calls never open panes or send Apple Events. Separate explicit automation actions.
- Use direct Apple SDK calls for read-only permission checks on macOS, compiled with CGO_ENABLED=1. The native host protocol must change from 22.1 to 22.3 so a stale native binary cannot silently survive installation. No false "granted" from cross-compiled stubs.
- Add an authenticated restart route, one restart at a time; acknowledge before shutdown, wait for the old PID to disappear, then launch the same signed bundle through LaunchServices. Reload the existing browser page only when the old session token is rejected. No signature changes during restart.
- Migration installer resets only the bundle's Accessibility, ScreenCapture and AppleEvents permissions on host replacement or explicit repair; no global resets, no Keychain changes. This installer is not released and still requires real migration testing.

## Gates
The audit workflow intentionally does not upload an installable artifact. It tests actual process restart on macOS, SDK read-only permissions and regression logic. Passing cannot validate the user's interactive TCC grants, Finder clicks, or cross-application accessibility actions. Record them as outstanding, never label the product fully ready based on CI alone.
