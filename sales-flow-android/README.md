# Android native preview
Standalone ARM64 Android app wrapping the RC2 local Python core, not a remote controller. No Mac or Termux required. A WebView displays the local server and the app keeps its user-started worker in a foreground service. QR requires a second screen; phone code login is an alternate route. No credentials in source.
This is experimental: desktop unit tests, APK signature and ABI checks do not prove Android runtime or live Telegram delivery. The build is debug signed, not a stable update channel. Android can stop the service; there is no reboot autostart. Test on a real device before enabling monitoring; leave approval mode by default.

Preview.2 fixes ambiguous CookieManager, verifies the loopback server with a fresh HMAC challenge before handing off credentials, requires exact same-origin JSON mutations, and gates compilation on loopback API integration tests. These are host-side tests, not device tests. Same-phone login uses phone code; QR still needs a second screen. Full equivalence to macOS 0.6.1 cannot be claimed from RC2.

Preview.3 improves phone/code input, Telegram error messages and UI request ordering; adds seven mock login regression tests. No real account in CI. Debug APKs built on separate hosted runners may use different signing keys; do not uninstall a configured app without planning session/settings migration.
