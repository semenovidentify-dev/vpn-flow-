# Server Lab 1
Experimental branch, not a production replacement. Existing Mac engine still requires own Telegram API credentials. No live Telegram integration or scraping implemented: Telegram terms restrict automated data collection (https://telegram.org/tos). Synthetic browser test only.

Mac: run existing RC2-based Mac service, then from this folder `python3 gateway.py --init-token` once; `python3 gateway.py` starts a loopback-only gateway (127.0.0.1:47823). Use --home and --core-port if needed. Remote access requires a private HTTPS reverse proxy with authenticated private network ACL, e.g. Tailscale Serve (never Funnel); never expose port directly. Proxy must preserve Authorization and avoid logging credentials. Separate pairing token in ~/.salesflow-remote/token, 0600. No Telegram credentials transmitted. Endpoints GET /v1/status and POST /v1/stop (JSON {}). Emergency stop does not cancel sends already in flight. No remote start or sending.
Browser probe: install playwright and chromium then run python3 web_probe.py. Measures local DOM observation, NOT end-to-end Telegram latency.
Next: validate TLS/ACL with Mac and phone, permitted Telegram transport, private-channel selection, offline catch-up and 72h soak. No claim of API-free parity.

Android: install the separate lab app only after CI passes. Choose Mac — remote mode, enter private HTTPS origin and separate gateway token. Token is in memory only, not saved; status and stop only. Local mode remains available, independently stored. Do not start two monitoring instances with the same bot. No public release yet.
