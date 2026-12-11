# Sales Flow Server Lab — test installation

This is an experimental remote controller and isolated Mac core, not a production or API-free Telegram client.

## Mac
Use the verified ARM64 application ZIP only. Extract and drag Sales Flow Server Lab.app to Applications. This is separate from the original Sales Flow. Do not copy sessions, start both with the same Telegram account/bot, or delete your previous app. The bundle is ad-hoc signed, not notarized. On macOS, if necessary, approve only this verified app using Privacy & Security. Never disable Gatekeeper globally.

Open the lab app. Confirm that its browser UI opens on localhost:47824 and that it starts with monitoring off. Telegram API keys must be entered locally, if available. Use search-only mode for initial live tests.

## Gateway
Extract the companion gateway ZIP to a private directory. Python 3 is required for this separate component. Initialize its pairing token once with python3 gateway.py --init-token. Do not paste the token into chat or logs. Start with python3 gateway.py for local-only testing. The gateway defaults to local port 47823 and the private socket of the lab core. Never forward port 47824 or the plaintext gateway to the internet.

Run `python3 preflight.py` after opening the lab core and initializing the pairing token. Its JSON report contains only check codes and aggregate status, not tokens, usernames, source names or paths. It is read-only and does not check the external route. Exit code 1 means a local prerequisite is missing or unsafe.

See REMOTE_DEPLOYMENT.md for prerequisites before external access. No VPS, certificates or public endpoint are automatically installed. For a trusted private HTTPS route, either configure a private authenticated proxy or use the Mac TLS mode with your own trusted certificate. Do not bypass Android certificate checks. For optional autostart see README.md.

## Android
Install SalesFlow-Remote-Lab.apk only after checking its SHA-256. It is an experimental APK signed with the CI debug key but marked non-debuggable; future builds may use a different key. An in-place update may fail. Do not uninstall the standalone V4 or erase data to fix that. Pair only with the approved private HTTPS origin and separate gateway token. No Telegram API keys or bot token are entered in the remote controller.

## Acceptance checks
1. Local Mac UI starts, stops and restarts without changing existing Sales Flow.
2. Gateway status and diagnostics return expected results; wrong token fails.
3. Private HTTPS route works over Wi-Fi and LTE, including with the existing Android VPN enabled.
4. Remote stop is persisted; existing in-flight operations may finish.
5. Telegram authorization, permitted sources and search-only monitoring are validated independently before any actual sending.

Verify SHA-256 files before installation. No live Telegram account, physical Mac, Pixel, or actual VPS was tested by CI; the operator must approve and validate these before production use.
