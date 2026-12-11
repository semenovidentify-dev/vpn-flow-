# Server Lab 12
Experimental branch, not a production replacement. Isolated Mac engine still requires own Telegram API credentials. No live Telegram integration or scraping implemented: Telegram terms restrict automated data collection (https://telegram.org/tos). Synthetic browser test only.

Mac: run the isolated Sales Flow Server Lab Mac core, then from this folder `python3 gateway.py --init-token` once; `python3 gateway.py` starts a loopback-only gateway (127.0.0.1:47823). Use --home and --core-port if needed. Remote access requires a private HTTPS reverse proxy with authenticated private network ACL, e.g. Tailscale Serve (never Funnel); never expose port directly. Proxy must preserve Authorization and avoid logging credentials. Separate pairing token in ~/.salesflow-remote/token, 0600. No Telegram credentials transmitted. Endpoints GET /v1/status and POST /v1/stop (JSON {}). Emergency stop does not cancel sends already in flight. No remote start or sending.
Browser probe: install playwright and chromium then run python3 web_probe.py. Measures local DOM observation, NOT end-to-end Telegram latency.
Next: validate TLS/ACL with Mac and phone, permitted Telegram transport, private-channel selection, offline catch-up and 72h soak. No claim of API-free parity.

Android: separate lightweight remote-only app in sales-flow-remote-android. No Python or background service. Enter private HTTPS origin and separate gateway token. Token stays in memory unless explicitly saved; status, diagnostics and stop only. For local mode use original V4. No public release yet. Screen capture disabled in remote client. The private overlay routing and TLS require on-device validation.

Lab 3: GET /v1/diagnostics returns numeric aggregates only (sample count, p50, p95, uptime, memory and CPU). No event logs, chat content or credentials. Remote screen shows actual core metrics, not synthetic DOM timings. Empty metrics mean no measurements, not zero delay. Tests exercise actual local HTTP round trips and redirect rejection without a real Telegram account. macOS CI may remain unavailable due to runner queue.

## Optional macOS login launch agent (Lab 4)
This prepares the gateway only; it does not start Telegram, change the existing core, prevent sleep, or install anything remotely. Run as the normal Mac user, never sudo. Python 3 must remain installed at its original path. First initialize the pairing token as above, then:
```sh
python3 prepare_launch_agent.py
launchctl bootstrap "gui/$(id -u)" "$HOME/Library/LaunchAgents/media.semenov.salesflow.gateway.plist"
launchctl print "gui/$(id -u)/media.semenov.salesflow.gateway"
```
The gateway starts at login and restarts after exit with launchd throttling. Test after logout/login, and after a crash. To stop it:
```sh
launchctl bootout "gui/$(id -u)/media.semenov.salesflow.gateway"
```
To disable it for future logins, after bootout remove only the named plist. To upgrade, stop the old agent, remove its plist and the lab gateway.py and gateway.log inside ~/.salesflow-remote, keep the token, and rerun preparation. Existing files are never overwritten by the installer. No token value in plist or process arguments. Local log currently contains gateway startup and runtime errors only; do not share unreviewed logs. This has not been validated with a real macOS login session yet. Existing Sales Flow core still needs its own autostart and network configuration.

Lab 5: pair once after verified status; explicitly save origin and token with AES-GCM using Android Keystore, no plain-text preferences. Saved origin is locked until forgotten. Stop requires a recent successful status for the exact pairing (60 seconds), and confirmation. App checks saved connection once on launch; no background polling. Forget removes local encrypted pairing, not the server token. TLS validation remains standard; private routing is still required. Keystore persistence and Android UI behavior need physical-device testing. CI runs for different commits no longer automatically cancel one another.

Lab 6: Mac core source picker lists up to 500 existing dialogs on explicit request; excludes personal, left and protected dialogs. Adding an existing private invitation uses Telegram CheckChatInviteRequest rather than joining again. Baseline no longer advances before duplicate validation. Requires registered Telegram API and live-account validation. No changes to stable V4 branch.

## Remote access decision
Android supports one active VpnService: https://developer.android.com/reference/android/net/VpnService. Tailscale on the phone and Obhodus cannot be assumed to run together. Prefer ordinary HTTPS from the remote app through the existing network route. Candidate deployment: Mac initiates a restricted outbound tunnel to an owner-controlled VPS, with a TLS endpoint authenticated by a real certificate, private access policy and rate limits. Keep Mac gateway loopback-only; do not expose raw ports or publish token. Where feasible TLS should terminate on Mac (TCP relay, not credential-visible reverse proxy). No VPS config, certificate or relay deployed in this branch; validate the real route with Obhodus enabled before rollout. A separate Tailscale connection remains an optional manual mode only.

Lab 7: separate durable recovery cursor from live high-water mark, bounded ordered recovery batches, serialized recovery, pause on Telegram FloodWait, no recovery advancement while stopped. Legacy cursor migrates before live handlers attach; cannot recover already skipped historical messages retroactively. Pending recovery resumes after the health check. Real disconnect/reconnect and live delivery still require registered keys and testing; this does not create an API-free transport.

Lab 8: move automatic lead card after the confirmed/failed send outcome, rather than awaiting Bot API card first (old timeout up to 15 seconds). Enforce existing rate limit, stop, search mode, automatic-mode/freshness and Telegram pause immediately before send inside the serialized send lock. Persist FloodWait pause before releasing lock. No rate limits lowered. Explicit user approval still required where applicable. Five new regression tests. Real end-to-end delay, account access and opt-in permitted sources remain unverified.

Lab 9: reconcile persisted interrupted sends before serving requests or accepting live updates. Previously unfinished drafts recovered at startup require confirmation instead of automatic dispatch. Stopped core leaves unfinished drafts untouched. Cap live-message tasks at 32, mark recovery pending on overflow or handling error; cancel tracked background work before closing SQLite. Five new regression tests. No claims of zero message loss or live-account verification. Existing no-API blocker and remote deployment remain unresolved.

Lab 10: optional TLS terminates inside the loopback Mac gateway, with a private key, TLS 1.2 minimum, bounded connection workers, and TLS handshake timeout. Android uses normal certificate and hostname validation; no trust bypass. Added local real HTTPS tests and launch-agent TLS argument tests. The default non-TLS mode is ONLY for a trusted local reverse proxy; do not use it through a public TCP relay. Production certificates, VPS and on-device verification are not configured. See REMOTE_DEPLOYMENT.md.

Lab 11: isolated Mac application uses app.salesflow.serverlab, app.salesflow.serverlab.daemon, port 47824, separate data directory SalesFlowServerLab. No automatic migration or credential copy; original app is not overwritten. Gateway and launch-agent defaults point to the lab core. Existing stable V4 branch unchanged. macOS ARM64 bundle CI must pass before publishing. Do not run both instances with the same account/bot. No live Telegram authorization without API keys.

Lab 12: add an offline integration gate running the actual Mac core source in a separate subprocess with a temporary profile, no account, no bot and no Telegram API credentials. Verify authenticated status, numeric diagnostic data, denied requests, persisted remote stop, core unavailable response and restart. This is a Linux CI test; it does not replace macOS bundle launch verification or live Telegram testing. No new APK version for this test-only change.
