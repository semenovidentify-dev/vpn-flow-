# MusicFlow Android 0.1.15-alpha

Lightweight remote control for the MusicFlow Mac companion. Audio continues to play on the Mac. The app combines the existing server-hosted UI with Android's native `MediaSession`, `PlaybackState` and remote `VolumeProvider`; there is no local audio engine, native library, Kotlin runtime, analytics or cloud backend.

## Behavior

- Hardware volume keys request the Android remote-volume UI and change verified Mac volume in 5-point steps. The Android-only embedded volume control is hidden and its input handlers are disabled; the Mac web UI remains compatible. Repeated keys are combined and resolved against fresh server state. Pairing/settings and disconnected states return keys to the phone.
- The system media card supports previous, play/pause, next and seeking. Current artwork is decoded on an independent worker, cached in up to 2 MiB of RAM, and supplied to the system MediaSession. Android controls the system card design. Pairing and connection failures use one in-app screen. Previous sends one `previous` command; positions are converted from server seconds to Android milliseconds.
- The visible WebView forwards existing status responses through an origin-scoped `WebMessagePort`. There is no second foreground polling loop.
- `onStop` pauses WebView JavaScript timers. The native foreground service checks state every 15 seconds while playing, 30 seconds in power-save/thermal-conservation mode and 60 seconds while paused. It stops after five paused minutes in the background, or three failed background updates. No wake lock, periodic job or boot receiver is used. Network commands trigger immediate confirmation.
- Android 17 (target API 37) requests local-network access before either native or WebView requests. Pairing data stays in app-private storage and is excluded from backup/device transfer. HTTP remains unencrypted: use the paired trusted network.

The 0.38 Mac server has no state-push endpoint. A bounded native refresh is needed to notice changes made in Chrome while the phone UI is closed. Screen-off delivery remains subject to Android power management; the app does not bypass Doze.

## Build and verification

JDK 17, Gradle 9.5.0, AGP 9.3.3, SDK `platforms;android-37.0`, Build Tools 36.0.0. Minimum Android API 31. From the repository root:

```sh
gradle -p musicflow-android :app:assembleDebug :app:assembleCandidate :app:assembleRelease :app:lintCandidate --no-daemon
```

The release APK is unsigned until a signing key is supplied. CI debug APKs use a temporary debug certificate. The recommended test artifact is `app-candidate.apk`: **MusicFlow Test**, package `media.musicflow.remote.candidate`. It installs beside the original MusicFlow, preserving its pairing and avoiding the different-certificate update problem. Pair the test app separately. It is a debuggable alpha, not a production release. No signing key is committed. WebView inspection is enabled only in debuggable builds.

Android's artwork adapter now shares in-flight neighbor requests and decoded cached images, retains the last decoded cover, rejects stale results, and defers new work while a cover touch is held. The ambient layer is a cached 64px canvas raster with the original blur/saturation, avoiding PNG/base64/Blob encoding and a second image decode. The cache remains bounded at six covers; queue thumbnails retain their separate 50-entry limit. Original gesture handlers and playback commands remain the source of truth.

`tests/fixtures/mac-0.38.1/` contains the exact packaged Mac web assets, with hashes in `provenance.json`. `real_ui_browser.cjs` compares Work web behavior, pinned Android 0.1.14 overlays and current overlays on these assets. `android_real_ui.cjs` drives the actual APK with touch gestures, verifies native session/lifecycle behavior, and captures the full player, queue, lyrics and system player. Only the backend tracks and artwork are synthetic. See [test instructions](tests/README.md). CI retains pairing diagnostics separately from full-interface screenshots.

Endpoint validation, connection probing and volume batching have plain Java tests under `tests/`. The CI pairing test retains Android 16 compatibility coverage. A separate local API 37 ARM64 emulator run verified permission denial/grant, wrong keys, state forwarding, system controls, screen-off volume, reconnect and zero background WebView requests. This is not a physical Pixel 10 battery, temperature or GPU benchmark.

Mac UI/Chrome fixes are separate from this APK. The verified companion candidate is based on the supplied 0.38 binary with rebuilt embedded resources; complete Go sources were not supplied. The 0.39 patch was reviewed only, never installed.

## Official references

- [Remote playback and volume](https://developer.android.com/reference/android/media/session/MediaSession#setPlaybackToRemote(android.media.VolumeProvider))
- [WebView timer lifecycle](https://developer.android.com/reference/android/webkit/WebView#pauseTimers())
- [Android 17 local network access](https://developer.android.com/privacy-and-security/local-network-permission)
- [Foreground service types](https://developer.android.com/develop/background-work/services/fgs/service-types)
- [API 37 build compatibility](https://developer.android.com/build/releases/agp-9-3-0-release-notes)

