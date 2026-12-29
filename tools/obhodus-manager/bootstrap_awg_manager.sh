#!/usr/bin/env bash
# Manager 1.3.21 pinned source downloader. User executes on own VPS.
set -euo pipefail
umask 077
ref="${1:-}"
[[ "$ref" =~ ^[0-9a-f]{40}$ ]] || { echo "Expected exact reviewed commit"; exit 1; }
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
cd "$d"
mkdir qr-wheels
base=https://raw.githubusercontent.com/semenovidentify-dev/vpn-flow-/$ref/tools/obhodus-manager
cat > SHA256SUMS.txt <<'HASHES'
dacd8067bc169b2c634831c24c7373d64fb0861be67c412da27ca2587b8a2e1b  manager.py
8145eb97653a663dc8526f8d59a53a9eab25815f047ab01fe5162809423f8103  awg_manager.py
4d26f02d5be36f765998bc7d95d07d4a3f871f460c2a75317247bafc8b4bfcb4  awg_panel.py
e8e79979651f0818ebd1b8fb745dc760f4b9193df56c01b61b98d7fd96cb9bce  deploy_awg_manager.sh
16e64e0716c14960108e85d853062c9e8bba5ca8252c0b4d0231b9df4060ff4f  qr-wheels/qrcode-8.2-py3-none-any.whl
4a43e969b8f5aaafb2a415536c1a8ec7e341cd6a3f957fd5b5f32a4cfeed902c  qr-wheels/pypng-0.20220715.0-py3-none-any.whl
HASHES
while read -r sha name; do
    curl -fsSL --proto '=https' --connect-timeout 10 --max-time 60 "$base/$name" -o "$name"
done < SHA256SUMS.txt
sha256sum -c SHA256SUMS.txt
bash deploy_awg_manager.sh
