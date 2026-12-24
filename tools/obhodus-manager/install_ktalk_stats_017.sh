#!/usr/bin/env bash
# Independently verified KTalk session inventory candidate. No production secrets.
set -Eeuo pipefail
umask 077
case "${1:-}" in
  '') [[ $EUID -eq 0 ]] || { echo 'Run as root'; exit 1; }; VERIFY=0;;
  --verify-only) VERIFY=1;;
  *) echo 'Usage: install_ktalk_stats_017.sh [--verify-only]'; exit 1;;
esac
[[ $# -le 1 ]] || exit 1
D=$(mktemp -d)
trap 'rm -rf -- "$D"' EXIT
cd "$D"
case "$(uname -m)" in
 x86_64) ARCH=amd64; SUM=dc2e6029b824a1415709dfb019d6e841d6ce3562722f8e586f7c8c3e3409ea46;;
 aarch64) ARCH=arm64; SUM=69c032e446f5b9f68280e0dc38daa030cefcb1bb98b8a452d35983e3c1975d55;;
 *) echo 'Unsupported CPU'; exit 1;;
esac
curl -fsSL --retry 2 --connect-timeout 10 --max-time 150 --proto '=https' -o reserve.zip 'https://nightly.link/semenovidentify-dev/vpn-flow-/actions/runs/51567963670/obhodus-reserve-stats-017.zip'
printf '%s  reserve.zip\n' a0af843111d1abc3d2dcee84f4d3886cddf44adc9b37486bf4cd1fc8338fbdcb | sha256sum -c -
curl -fsSL --retry 2 --connect-timeout 10 --max-time 60 --proto '=https' -o deploy_reserve_stats.py 'https://raw.githubusercontent.com/semenovidentify-dev/vpn-flow-/f7dd8e0d8f31a180a46c2564812746b2c3f250a4/tools/obhodus-manager/deploy_reserve_stats.py'
printf '%s  deploy_reserve_stats.py\n' 79af216d004d8944a2777d360509edd474c4a066f6bf3f578b9b485453d5597e | sha256sum -c -
python3 - "$ARCH" <<'PY'
import sys,zipfile
from pathlib import Path
n='olcrtc-'+sys.argv[1]
with zipfile.ZipFile('reserve.zip') as z:
    assert z.getinfo(n).file_size<100*1024**2
    Path(n).write_bytes(z.read(n))
PY
printf '%s  olcrtc-%s\n' "$SUM" "$ARCH" | sha256sum -c -
python3 -m py_compile deploy_reserve_stats.py
if [[ $VERIFY == 1 ]]; then
    echo 'PINNED KTALK STATS BOOTSTRAP PREFLIGHT PASS'
else
    python3 deploy_reserve_stats.py --candidate "./olcrtc-$ARCH" --sha256 "$SUM"
fi
