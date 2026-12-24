#!/usr/bin/env bash
# Obhodus Manager 1.3.3, fixture-isolated deployment. No credentials in this file.
set -Eeuo pipefail
umask 077
case "${1:-}" in
  '') [[ $EUID -eq 0 ]] || { echo 'Run as root'; exit 1; }; VERIFY=0;;
  --verify-only) VERIFY=1;;
  *) echo 'Usage: install_manager_133.sh [--verify-only]'; exit 1;;
esac
[[ $# -le 1 ]] || exit 1
D=$(mktemp -d)
trap 'rm -rf -- "$D"' EXIT
cd "$D"
REF=66b2bca1fe25c71ea6e10c981f4757bdcc1648ec
API=https://api.github.com/repos/semenovidentify-dev/vpn-flow-/contents/tools/obhodus-manager
RAW=https://raw.githubusercontent.com/semenovidentify-dev/vpn-flow-/$REF/tools/obhodus-manager
for F in manager.py telegram_alerts.py stage_core.py activate_core.py test_manager.py test_stage_core.py test_activate_core.py deploy_manager.sh; do
    if ! curl -4 -fsS --retry 2 --connect-timeout 10 --max-time 60 --proto '=https' -H 'Accept: application/vnd.github.raw+json' "$API/$F?ref=$REF" -o "$F"; then
        curl -4 -fsSL --retry 2 --connect-timeout 10 --max-time 60 --proto '=https' "$RAW/$F" -o "$F"
    fi
done
sha256sum -c - <<'SUMS'
27461283f3f5990133d779efca7dc9aa25226f01de216fdfdc0ab696f562e64a  manager.py
f79dbc21ed15cd92ff8e4db94e84322f9076c3e279788a585278c3ec4c075ff2  telegram_alerts.py
a43c37463e54f6ff97b83bd5242d77c9d7eee9d4c08112d98c14ef5ed2544461  stage_core.py
08a882cfb46873d434b80f5d1528bc17a1fb186bc4013f90fc7245e08f38d597  activate_core.py
12d0adefcaaf01895e1e9562c405efb28b1bf1e40a71f3e40dc99f1b96d3ffb1  test_manager.py
9a14af46b5b22b70e9d8433bf397ccda28e779b729f446432cddc49ab4f40b86  test_stage_core.py
177138220f3d56ff94144a92392c8cc61d800fdea571bd74dd2f4cee10613ef0  test_activate_core.py
5152c67ee81849e6a26a6e927f787acabd7ba0d23d0db7ca19e80d3d96058d85  deploy_manager.sh
SUMS
bash -n deploy_manager.sh
if [[ $VERIFY == 1 ]]; then
    python3 -m py_compile manager.py telegram_alerts.py stage_core.py activate_core.py test_manager.py test_stage_core.py test_activate_core.py
    python3 -m unittest -v test_manager test_stage_core test_activate_core
    echo 'PINNED MANAGER BOOTSTRAP PREFLIGHT PASS'
else
    bash deploy_manager.sh
fi
