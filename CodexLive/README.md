# Codex Live — development prototype
Native Apple ActivityKit / WidgetKit application, not an overlay and not a modified system component. macOS 27.3+ and Apple Silicon. On a notchless Mac, Apple decides Live Activity position in the menu bar, not the center. Only supported Dynamic Island Macs receive the system notch placement.
Run with Xcode 27.3 SDK: `bash CodexLive/build.sh`. The app and its embedded widget extension receive **ad hoc development signatures**, not Developer ID or notarization. Local extension registration and ActivityKit authorization may require normal Xcode development signing; the build does not waive Gatekeeper or modify security settings. For distribution use standard developer signing and notarization.
Open the app and click Show Live Activity. No login prompts, Google permissions, accessibility, private frameworks, model requests, raw account/session files, or account state modifications. It reads only the installed, already-authorized Codex CLI's official app-server rate limit RPC. Auto-refresh is optional at ten-minute intervals while host is running; last confirmed data is marked stale after 15 min. The system can terminate activities. Quit/disable refresh if desired.
References:
- https://developer.apple.com/videos/play/tech-talks/111467/
- https://developer.apple.com/documentation/widgetkit/developing-a-widgetkit-strategy/
- https://developer.apple.com/documentation/activitykit/displaying-live-data-with-live-activities
- https://developer.apple.com/documentation/xcode/creating-distribution-signed-code-for-the-mac
- https://github.com/openai/codex/blob/main/codex-rs/app-server/README.md

For local Xcode development signing, use the included XcodeGen `project.yml` with an installed XcodeGen tool (`xcodegen generate` in CodexLive), then open the generated project and select your legitimate Apple Development team for both targets. The source manifest is provided as a handoff, not a separately tested signing guarantee.

## GUI-only local development handoff
The included `CodexLive.xcodeproj` opens directly in Xcode 27.3+; no XcodeGen or terminal is required. In Xcode select the CodexLive project, select each of the two targets (CodexLive and CodexQuotaActivity), Signing & Capabilities, enable Automatically manage signing and select your legitimate Apple Development team. Select CodexLive > My Mac and click Run. An Apple Account and a valid development profile may be required by Xcode. This project has not yet been compiled in Xcode: the hosted runners never acquired a machine. Apple system authorization and actual display remain unverified. Do not disable SIP or Gatekeeper.

0.1.1: visible read-only CLI detection, signed official ChatGPT.app/Codex.app discovery via LaunchServices and exact current nested binary path, manually chosen CLI, scrollable enlarged host, independent no-quota test activity, explicit ActivityKit status and errors. Test does not query any account. Official desktop layout reference: https://github.com/openai/codex/issues/48214. Actual 0.1.0 local GUI build was reported by user; 0.1.1 still requires a compile/run verification.

## 0.2.0 combined native experiment
One ActivityKit activity hosts media and Codex quotas. It reuses the already-installed first-party Island Flow extension's narrow local bridge: QUIT the old Island Flow first, click Connect Existing Yandex Extension, and start one Activity. No extension changes. The host can restore the old manifest explicitly via Disconnect. A missing quota is shown as unknown. WidgetKit supports buttons via LiveActivityIntent; timeline is display-only, not a falsely interactive Slider. System positions the activity; native centered placement on notchless 26C91 is unconfirmed. Keep security settings enabled. Compilation of the combined experiment and actual browser/intents must be validated before release.
