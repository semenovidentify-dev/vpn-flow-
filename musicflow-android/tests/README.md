# MusicFlow verification

The full UI fixture is the unmodified HTML, CSS, JS and optics image extracted
from the user's existing Mac 0.38.1 release archive, verified against its resource
manifest. `fixtures/mac-0.38.1/provenance.json` records SHA-256 values. No Mac
binary, user pairing key, playback history or Chrome profile is included.
The six landscape PNGs and thirty test tracks are synthetic test data.

Install Playwright 1.65.2 and Chromium in a disposable tools directory, then run
from the repository root (a checkout containing commit `afa70c93` is required):

```sh
MF_ASSERT_FIXED=1 node musicflow-android/tests/real_ui_browser.cjs
MF_APK=musicflow-android/app/build/outputs/apk/candidate/app-candidate.apk node musicflow-android/tests/android_real_ui.cjs
```

The Android test needs a running **disposable emulator**, not the user's phone:
it clears only its test package's preferences and installs the supplied APK.
It uses the actual packaged UI served at the emulator's host address
`10.0.2.2:18766`, a public test-only key, and the actual native Activity/service.
Pairing is driven through the native screen. Player actions use real Android
touch input; the system control check addresses the remote MediaController.
Reentry uses the same Activity flags as the session intent, not a claimed tap
on the SystemUI tile. Screen-off volume and background traffic are also checked.

Optional environment settings:

- `PLAYWRIGHT_MODULE`: absolute path to an installed Playwright module.
- `CHROME_PATH`: browser executable for the desktop test.
- `MF_TEST_OUTPUT`: destination for PNGs and JSON reports.
- `ADB`: adb executable; `ADB_ARGS`: JSON array, e.g. `["-s","emulator-5554"]`.
- `MF_PACKAGE`: package under test, default `media.musicflow.remote.candidate`.
- `PORT`: isolated synthetic server port, default 18766.
- `MF_BASELINE=1`: screenshot/manual-swipe check for older uninspectable APKs.

The desktop comparison runs one controlled cold and warm scenario per version,
with a 900ms delayed neighbor response. It reports observed intervals, not a
statistical benchmark or Pixel FPS. Additional assertions cover cancelled/held
touches, delayed stale images, pause/seek, lyrics, visible queue thumbnails and
five viewport sizes. The Android screenshots are actual emulator captures, not
browser mockups. API 37 ARM64 is checked locally; CI covers API 36 x86_64.

`android_pairing_smoke.py` remains a small diagnostic fixture for native pairing,
invalid credentials and lifecycle. Its screenshots are **not** design evidence.
CI uploads those separately from `MusicFlow-full-interface-screenshots`.

Physical Pixel 10/Tensor smoothness, power and thermal measurements still require
the device. The installed Mac app and extension are not modified by these tests.
