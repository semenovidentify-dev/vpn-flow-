#!/usr/bin/env bash
# Stage 1 only: installs an inactive DDNS updater; no changes to VPN, DNS, Nginx or certificates.
set -Eeuo pipefail
umask 077
REF=a298d6b10d6a5e706ec48bf8f6987a26a01fdcb0
API=https://api.github.com/repos/semenovidentify-dev/vpn-flow-/contents/tools/obhodus-ip-sync
FILES=(ip_sync.py test_ip_sync.py obhodus-ip-sync.service obhodus-ip-sync.timer audit_live.py test_audit_live.py manager_domain.py test_manager_domain.py watch_ip.py test_watch_ip.py obhodus-ip-watch.service)
case "${1:-}" in
  --verify-bundled) cd "$(dirname "$0")"; VERIFY=1;;
  --verify-only|'') D=$(mktemp -d); trap 'rm -rf -- "$D"' EXIT; cd "$D"
    for F in "${FILES[@]}"; do curl -4 -fsS --retry 2 --connect-timeout 10 --max-time 60 --proto '=https' -H 'Accept: application/vnd.github.raw+json' "$API/$F?ref=$REF" -o "$F"; done
    VERIFY=0; [[ "${1:-}" != --verify-only ]] || VERIFY=1;;
  *) echo 'Usage: install_stage1.sh [--verify-only|--verify-bundled]'; exit 1;;
esac
sha256sum -c - <<'SUMS'
f0485abb8343ead556f7f42247ef109cdae0348aad92b5b2fd7043884e7fabb8  ip_sync.py
86bb3699863a153fb3c824e3007050cf6819cd40e214639d1a09120ac42aee51  test_ip_sync.py
97f73304141f5538f7e4f5f19eecacfd5320ecd07716ea4c79841972e476e18e  obhodus-ip-sync.service
3dbfcdf9da9b3138869ac6fab03dcd3d461939a134ae1db90c6aee2d08ff58d9  obhodus-ip-sync.timer
a15d3409c9adb66c1ce4ded213de6f9fa7f4f49d6b7aa56c11ffa22015011346  audit_live.py
4a9b68e8e0baa7caa6e654528e9b3fd4255004e88f632838bfcb30b16c09f4e2  test_audit_live.py
292f17acb3e31ed697efdf4696f4b521841cc6fb862d1bebaeca01a91b73fa47  manager_domain.py
18589c3066d2253979fd3f8c979ec2246e814eca2ec7960af7f4a872ace70a98  test_manager_domain.py
24cd2b3cd8ca96dad84181a83f978469b2d8ec5f1dbb63880f993bdb5df8a528  watch_ip.py
d49edf8abddd866ea912f80d18f0565e00f67cb7faad08ceae83a56c96c0ec3f  test_watch_ip.py
dbc83cd49ebe990889889a3e8c838e3dec21416f5b67446b06a268f4345b4719  obhodus-ip-watch.service
SUMS
python3 -m unittest -q test_ip_sync test_audit_live test_manager_domain test_watch_ip
if [[ $VERIFY == 1 ]]; then echo 'IP SYNC SOURCE PREFLIGHT PASS'; exit 0; fi
[[ $EUID -eq 0 ]] || { echo 'Run as root'; exit 1; }
for C in ip dig docker systemctl; do command -v "$C" >/dev/null || { echo "$C missing"; exit 1; }; done
for P in /opt/obhodus-ip-sync /etc/obhodus-ip-sync /etc/systemd/system/obhodus-ip-sync.service /etc/systemd/system/obhodus-ip-sync.timer /etc/systemd/system/obhodus-ip-watch.service; do
  [[ ! -e "$P" && ! -L "$P" ]] || { echo "Existing IP Sync installation; no changes"; exit 1; }
done
read -rp 'Имя DuckDNS (без .duckdns.org): ' LABEL
[[ $LABEL =~ ^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$ ]] || { echo 'Некорректное имя'; exit 1; }
printf '{"provider":"duckdns","subdomain":"%s"}\n' "$LABEL" > config.json
# Prevent installation before the dedicated domain already points at this exact VPS.
python3 ip_sync.py check --config config.json
read -rsp 'Токен DuckDNS (скрытый ввод): ' TOKEN; echo
[[ $TOKEN =~ ^[a-fA-F0-9]{8}(-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12}$ ]] || { echo 'Некорректный токен'; exit 1; }
printf '%s\n' "$TOKEN" > token
unset TOKEN
install -d -m 755 /opt/obhodus-ip-sync
install -d -m 700 /etc/obhodus-ip-sync
install -m 755 ip_sync.py audit_live.py manager_domain.py watch_ip.py /opt/obhodus-ip-sync/
install -m 600 config.json token /etc/obhodus-ip-sync/
install -m 644 obhodus-ip-sync.service obhodus-ip-sync.timer obhodus-ip-watch.service /etc/systemd/system/
systemctl daemon-reload
# Timer is deliberately not enabled; user must first migrate and verify clients.
echo 'IP SYNC INSTALLED — TIMER AND WATCHER OFF — VPN UNCHANGED'
