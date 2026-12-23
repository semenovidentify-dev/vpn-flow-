# Native Android fixture (test only)

Independent native app, separate package, no network or disk credential storage. Use only a fresh GitHub Actions emulator. The temporary source module is built separately and never bundled with Flow Vault.

Build: copy `test-fixture` to `flow-vault/test-fixture` on runner, append `include(":test-fixture")` to settings, then `gradle -p flow-vault :test-fixture:assembleDebug`. Upload only fixture APK to a separate private/action artifact. Add download step separately to the existing emulator job. After existing normal and font-scale CI tests finish, run `adb install -t fixture-debug.apk` and `python3 check-native-save.py`. If script fails, report observed point; don't mistake existing normal CI success for native save success. No screenshot/UI dump output should be printed or persisted.

Two separate markers prove system Save dialog for a genuinely external native form, and Save handoff to Vault. Neither alone proves biometric/PIN acceptance or actual save. On the real Pixel: before storing actual credentials, choose Flow Vault as temporary provider, navigate to dummy native login, enter dummy values, submit, select OS Save, approve PIN/biometric, confirm review, check dummy record, cancel second attempt, then restore Google if desired.

For CI full-path test, add independent emulator test with known test-only device PIN `adb shell locksettings set-pin 123456`, but system credential UI varies by image and is not yet verified. Never bypass authentication, inject application internals, or run this against the real Pixel. Gating on two markers after test stabilized is preferable to treating speculative script success as proven.
