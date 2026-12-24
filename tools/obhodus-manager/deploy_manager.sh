#!/usr/bin/env bash
# Execute from a verified checkout of the reviewed release commit as root.
# Only changes Manager files and restarts obhodus-manager.
set -Eeuo pipefail
umask 077
cd -- "$(dirname -- "$0")"
APP=/opt/obhodus-manager
STATE=/var/lib/obhodus-manager
UNIT=obhodus-manager.service
FILES=(manager.py stage_core.py activate_core.py telegram_alerts.py)
[[ $EUID -eq 0 ]] || { echo "Run as root"; exit 1; }
[[ -d "$APP" && ! -L "$APP" && -d "$STATE" && ! -L "$STATE" ]] || exit 1
[[ -f "$APP/manager.py" && ! -L "$APP/manager.py" && -f "$STATE/password" ]] || exit 1
systemctl is-active --quiet "$UNIT"
systemctl is-active --quiet ghostlane-mts.service
CORE_ID=$(systemctl show ghostlane-mts.service -p InvocationID --value)
KTALK_ID=''
if systemctl is-active --quiet obhodus-reserve-ktalk.service; then
    KTALK_ID=$(systemctl show obhodus-reserve-ktalk.service -p InvocationID --value)
    [[ "$KTALK_ID" =~ ^[0-9a-f]{32}$ && "$KTALK_ID" != 00000000000000000000000000000000 ]] || exit 1
fi
[[ "$CORE_ID" =~ ^[0-9a-f]{32}$ && "$CORE_ID" != 00000000000000000000000000000000 ]] || exit 1
python3 -m py_compile manager.py telegram_alerts.py stage_core.py activate_core.py test_manager.py test_stage_core.py test_activate_core.py
python3 -m unittest -v test_manager test_stage_core test_activate_core
[[ ! -L "$STATE/core-operation.lock" ]] || exit 1
exec 9>>"$STATE/core-operation.lock"
flock -w 15 -x 9
[[ ! -e "$STATE/core-trial.json" ]] || { echo "Core trial pending; no deployment"; exit 1; }
BACKUP=$(mktemp -d /root/obhodus-manager-backup.XXXXXX)
for f in "${FILES[@]}"; do
    if [[ -e "$APP/$f" ]]; then
        [[ -f "$APP/$f" && ! -L "$APP/$f" ]] || exit 1
        cp -a -- "$APP/$f" "$BACKUP/$f"
    fi
done
rollback() {
    rc=$?
    trap - EXIT
    if (( rc != 0 )); then
        systemctl stop "$UNIT" || true
        echo "Manager deployment failed; restoring previous files: $BACKUP" >&2
        for f in "${FILES[@]}"; do
            if [[ -f "$BACKUP/$f" ]]; then
                cp -a -- "$BACKUP/$f" "$APP/$f" || rc=1
            else
                rm -f -- "$APP/$f" || rc=1
            fi
        done
        systemctl restart "$UNIT" || echo "Manager restart failed; use backup via SSH" >&2
    fi
    exit "$rc"
}
trap rollback EXIT
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM
# Quiesce even an older Manager that does not know the cross-process lock.
# Do not stop or restart the VPN service.
systemctl stop "$UNIT"
RING_SHA=$(sha256sum "$STATE/keys.txt" | cut -d ' ' -f 1)
for f in "${FILES[@]}"; do
    temp=$(mktemp "$APP/.manager-deploy.XXXXXX")
    install -m 0644 -- "$f" "$temp"
    mv -T -- "$temp" "$APP/$f"
done
systemctl restart "$UNIT"
python3 - <<'PY'
import base64,json,time,urllib.request
from pathlib import Path
token=base64.b64encode(('admin:'+Path('/var/lib/obhodus-manager/password').read_text().strip()).encode()).decode()
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
def fetch(path):
    req=urllib.request.Request('http://127.0.0.1:8790/'+path,headers={'Authorization':'Basic '+token})
    with opener.open(req,timeout=4) as r:
        return r.read()
for attempt in range(10):
    try:
        assert 'Manager 1.3.5 · МТС Линк / Контур.Толк'.encode() in fetch('')
        assert json.loads(fetch('?view=manifest'))['display']=='standalone'
        assert 'values' in json.loads(fetch('?view=telemetry'))
        assert 'widths' in json.loads(fetch('?view=history'))
        snapshot=json.loads(fetch('?view=snapshot'))
        assert 'transports' in snapshot['live'] and 'transport_default' in snapshot['live']
        assert 'ktalk_sync' in snapshot['live']['values'] and 'ktalk_users' in snapshot['live']
        assert 'ktalk_widths' in snapshot['history'] and 'ktalk_hist1' in snapshot['history']['values']
        assert 'values' in snapshot['live'] and 'widths' in snapshot['history'] and 'visible' in snapshot['billing']
        break
    except (OSError,ValueError,AssertionError,KeyError):
        if attempt==9: raise SystemExit('Authenticated Manager health check failed')
        time.sleep(1)
PY
systemctl is-active --quiet ghostlane-mts.service
[[ "$(systemctl show ghostlane-mts.service -p InvocationID --value)" == "$CORE_ID" ]]
[[ "$(sha256sum "$STATE/keys.txt" | cut -d ' ' -f 1)" == "$RING_SHA" ]]
if [[ -n "$KTALK_ID" ]]; then
    systemctl is-active --quiet obhodus-reserve-ktalk.service
    [[ "$(systemctl show obhodus-reserve-ktalk.service -p InvocationID --value)" == "$KTALK_ID" ]]
fi
trap - EXIT HUP INT TERM
echo "MANAGER READY; backup: $BACKUP"
echo "VPN core, configuration and access keys were not changed."
