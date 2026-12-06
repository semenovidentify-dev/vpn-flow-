# Sales Flow RC2 (Python, Apple Silicon)

Independent Python implementation; the older Go version and other projects remain unchanged.
The GitHub workflow builds a self-contained macOS ARM64 application and tests the extracted bundle. Install the ZIP from the successful workflow release, unzip, drag Sales Flow.app into Applications, open. First launch may need System Settings > Privacy & Security > Open Anyway because the bundle is ad-hoc signed, not notarized. Do not disable Gatekeeper globally. The local UI opens in your browser. Python need not be installed on the target Mac.

Telegram API credentials and bot token are configured locally on the Mac; no secrets are embedded. Live Telegram authorization and delivery require a separate consented test. Default mode is approval; no Telegram messages are sent in CI. Third-party lead providers are not verified.
