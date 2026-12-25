# Obhodus 35.6.352 → experimental YouTube settings UI

Rendering-only patch, exact effective base sha256:
`56975876eaccef06d6291e181b4b5bd354f8a1ecb732e19b7a29ea606fa2fa3e`.

## Materialize (no in-place edit)

```sh
python3 prepare_youtube_settings.py ../effective352/AndroidAppSettingsSheets.kt <new-output-dir>
```

All three generated Kotlin files belong together in
`sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/`.
The optional `youtubeSettings: YoutubeExperimentSettingsBinding353? = null`
parameter keeps **every existing call site visually and behaviorally unchanged**
unless the integrated controller supplies a non-null binding. The slot is
directly below the existing "Только на LTE" card at the root of settings, and
in the conventional connection settings route as well. The main screen, VPN,
routes, servers, production files and branch are untouched. The only other
source change is visibility of the existing 44×26dp lime switch renderer, so
the new row uses the actual existing design rather than a duplicate.

The card has one accessible switch, a static thin playback badge, experiment/
Wi-Fi subtitle, real-IP/regional/router VPN warning and a compact manually
triggered update action. It displays the latest **successfully applied** local
strategy timestamp (not the latest downloaded tag). No optimistic state,
spinner, callback registration, effect, coroutine, polling, file read, timer,
WakeLock, native loading or network call is performed by the component.
The two event lambdas are called only from human input.

## Controller integration contract (after service is ready)

Bind **inside** the settings-visible branch of the actual effective
`AndroidMainScreen.kt`, using the existing controller's lifecycle-aware UI
snapshot collection (if it exposes StateFlow). Do not add a competing service
observer or touch the main-screen layout. Example call-site shape:

```kt
youtubeSettings = YoutubeExperimentSettingsBinding353(
    state = actualControllerSnapshot,
    onEnabledChange = actualController::requestYoutubePreference,
    onUpdateStrategies = actualController::requestManualYoutubeUpdate,
)
```

The functions in this example are illustrative names, not an implemented
controller. Use the actual serialized controller APIs; keep null until both
events are wired and safe. The owner must persist the boolean preference
(default false). Never perform consent or strategy downloads on composition.
When explicit enable needs VPN permission, use the existing user-action consent
flow and do not persist active/ready state until permitted. `enabled` is the
stored request, not the native mode. `mode` reports actual local session,
ordinary RTC VPN, hold, unavailable, etc. Do not equate LocalWifiActive with
successful ad removal. `canEnable` reflects controller eligibility; user must
still be allowed to disable after network loss or during a strategy update.
`togglePending` only covers a short serialized transition; `canUpdateOnCurrentNetwork`
must mean a validated physical Wi-Fi generation and legal bounded manual probe.
Do not start a probe when a click in a stale generation arrives. Disable/off
must cancel ongoing experiments at the controller.

Map external store results to UI correctly:
- Fetching/Testing are explicit user-initiated phases, no hidden polling;
- Applied only after same-generation playback proof and durable write;
- UpToDate only on a verified unchanged update, not merely an HTTP response;
- NoCompatible, FailedRetained, CancelledRetained only when prior settings
  really remained intact;
- StorageUnavailable on uncertain atomic write / corrupt store: do not claim
  old settings preserved; use safe existing fallback;
- RolledBack after confirmed rollback.
- Set lastAppliedEpochMillis from current persisted working candidate
  `verifiedEpochSeconds * 1000` (not `lastCheckedEpochSeconds`); null means no
  persisted working update. If no eligible Wi-Fi profile, don't suggest a
  previous network's configuration was applied on the current network.

## Verification

`python3 test_overlay.py` checks hash, source anchor counts, null gating,
inert patch and rejection of altered base. `sh run-ui-state-tests.sh` exercises
all state combinations and no optimistic success claims with plain Kotlin/JVM.
The pure state model requires no Android or Compose dependencies. Full Compose
compile and physical UI tests belong to the subsequent integrated APK gate;
do not claim a ready APK or validated layout yet. UI tests should include
dark/light, font scaling, small viewport, switch semantics, cancellation with
Wi-Fi loss and real state/status return.
