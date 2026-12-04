# MusicFlow Android 0.1.8-alpha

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
gradle -p musicflow-android :app:assembleDebug :app:assembleRelease :app:lintDebug --no-daemon
```

The release APK is unsigned until a signing key is supplied. CI debug APKs use a temporary debug certificate. The standalone tested APK uses a separate local test certificate, so updating an older APK with another certificate requires uninstalling the old MusicFlow and pairing again. No signing key is committed.

Endpoint validation, connection probing and volume batching have plain Java tests under `tests/`. The CI pairing test retains Android 16 compatibility coverage. A separate local API 37 ARM64 emulator run verified permission denial/grant, wrong keys, state forwarding, system controls, screen-off volume, reconnect and zero background WebView requests. This is not a physical Pixel 10 battery, temperature or GPU benchmark.

Mac UI/Chrome fixes are separate from this APK. The verified companion candidate is based on the supplied 0.38 binary with rebuilt embedded resources; complete Go sources were not supplied. The 0.39 patch was reviewed only, never installed.

## Official references

- [Remote playback and volume](https://developer.android.com/reference/android/media/session/MediaSession#setPlaybackToRemote(android.media.VolumeProvider))
- [WebView timer lifecycle](https://developer.android.com/reference/android/webkit/WebView#pauseTimers())
- [Android 17 local network access](https://developer.android.com/privacy-and-security/local-network-permission)
- [Foreground service types](https://developer.android.com/develop/background-work/services/fgs/service-types)
- [API 37 build compatibility](https://developer.android.com/build/releases/agp-9-3-0-release-notes)

