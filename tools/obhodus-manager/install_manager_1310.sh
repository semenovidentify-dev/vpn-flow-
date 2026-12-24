#!/usr/bin/env bash
# Obhodus Manager 1.3.10, fixture-isolated deployment. No credentials in this file.
set -Eeuo pipefail
umask 077
case "${1:-}" in
  '') [[ $EUID -eq 0 ]] || { echo 'Run as root'; exit 1; }; VERIFY=0;;
  --verify-only) VERIFY=1;;
  *) echo 'Usage: install_manager_1310.sh [--verify-only]'; exit 1;;
esac
[[ $# -le 1 ]] || exit 1
D=$(mktemp -d)
trap 'rm -rf -- "$D"' EXIT
cd "$D"
REF=ffaa4052074961dbd7e608be8cbf307d894084d0
API=https://api.github.com/repos/semenovidentify-dev/vpn-flow-/contents/tools/obhodus-manager
RAW=https://raw.githubusercontent.com/semenovidentify-dev/vpn-flow-/$REF/tools/obhodus-manager
for F in manager.py telegram_alerts.py stage_core.py activate_core.py test_manager.py test_stage_core.py test_activate_core.py deploy_manager.sh; do
    if ! curl -4 -fsS --retry 2 --connect-timeout 10 --max-time 60 --proto '=https' -H 'Accept: application/vnd.github.raw+json' "$API/$F?ref=$REF" -o "$F"; then
        curl -4 -fsSL --retry 2 --connect-timeout 10 --max-time 60 --proto '=https' "$RAW/$F" -o "$F"
    fi
done
sha256sum -c - <<'SUMS'
4b55d8579d7466946d3c1251b29f57b883d710586a8de191a7ba265de5a39178  manager.py
f79dbc21ed15cd92ff8e4db94e84322f9076c3e279788a585278c3ec4c075ff2  telegram_alerts.py
a43c37463e54f6ff97b83bd5242d77c9d7eee9d4c08112d98c14ef5ed2544461  stage_core.py
08a882cfb46873d434b80f5d1528bc17a1fb186bc4013f90fc7245e08f38d597  activate_core.py
7fc5e9e030700f57b996a3bd7278369cef066e7058d6250db543bf5f5b747a85  test_manager.py
9a14af46b5b22b70e9d8433bf397ccda28e779b729f446432cddc49ab4f40b86  test_stage_core.py
177138220f3d56ff94144a92392c8cc61d800fdea571bd74dd2f4cee10613ef0  test_activate_core.py
f873e049413b7d9f5d000f6f03c9245ca91c9d8953693891a11f33dbefe21abb  deploy_manager.sh
SUMS
bash -n deploy_manager.sh
if [[ $VERIFY == 1 ]]; then
    python3 -m py_compile manager.py telegram_alerts.py stage_core.py activate_core.py test_manager.py test_stage_core.py test_activate_core.py
    python3 -m unittest -v test_manager test_stage_core test_activate_core
    echo 'PINNED MANAGER BOOTSTRAP PREFLIGHT PASS'
else
    bash deploy_manager.sh
fi
