# Web transport: feasibility gate 1

This branch is separate from the server lab and VPN. It is the next investigation, not a fully implemented replacement for Telethon. The existing synthetic DOM benchmark did not connect to Telegram.

Telegram prohibits data scraping in its terms (https://telegram.org/tos and https://telegram.org/tos/content-licensing). Official Web K is available at https://web.telegram.org/k/ and its source is at https://github.com/TelegramOrg/Telegram-web-k. Source availability is not authorization to automate extraction or bypass platform protections. No account session extraction, borrowed API keys, protected content bypass, automated third-party-channel scraping or automatic messaging in this probe.

## Run on the owner's Mac, with a dedicated test chat
Use a Python virtual environment:
```sh
python3 -m venv .venv-web
source .venv-web/bin/activate
python -m pip install playwright
python -m playwright install chromium
python probe.py
```
Log in manually in the official browser. Use only a chat/channel that you own and have created for tests, not actual lead sources. Confirm TEST, then send the generated random marker from a second device. The result checks whether this marker becomes visible without a separate API registration. It does NOT prove automatic monitoring across subscriptions, private-channel history, background operation or sending. The elapsed time includes manual action, not actual delivery latency. A timeout may mean the UI layout changed. The dedicated browser profile stays local and is sensitive; never upload it, copy sessions or send authentication codes.

## Next decision gate
1. Confirm real official web login and test marker on Mac.
2. Check platform permissions for any proposed production integration. For automated ingestion, prefer the permitted Bot API in owner-authorized sources, or a supported registered Telegram client. A manually selected message can be entered into the existing local filter; do not claim parity.
3. If permitted production transport is established, connect it to existing Incoming model and deterministic filters. Require stable source/message IDs, recovery, deduplication and explicit confirmation for uncertain sends.
4. Only then integrate with Mac daemon and Android remote. Do not spend further cycles on the gateway or promise a full API-free monitor before this gate.

CI tests only the validation and marker detector contract with fake page objects, no Telegram credentials and no live requests. Physical test requires the owner.
