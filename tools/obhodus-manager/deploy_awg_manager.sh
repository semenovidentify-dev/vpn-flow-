#!/usr/bin/env bash
# Execute from a checksum-verified reviewed 1.3.23 source package.
# Only replaces Manager code; never restarts AWG or the RTC services.
set -Eeuo pipefail
umask 077
cd -- "$(dirname -- "$0")"
APP=/opt/obhodus-manager
STATE=/var/lib/obhodus-manager
UNIT=obhodus-manager.service
FILES=(manager.py awg_panel.py awg_manager.py)
EXPECTED_BASE='510bc57e5b2c22f106ad838484a2505c7d781d274515a35b57edfeb76d90cbcb'
EXPECTED_PANEL='657f2136a812e6c4906a53d0c078bfaece6d6997ead4fa25303b0ef510c399be'
EXPECTED_BACKEND='8145eb97653a663dc8526f8d59a53a9eab25815f047ab01fe5162809423f8103'
[[ $EUID -eq 0 ]] || { echo 'Run as root'; exit 1; }
[[ -d "$APP" && ! -L "$APP" && -d "$STATE" && ! -L "$STATE" ]] || { echo 'Existing Manager not found'; exit 1; }
[[ -f "$APP/manager.py" && ! -L "$APP/manager.py" && -f "$STATE/password" && ! -L "$STATE/password" ]] || exit 1
[[ "$(sha256sum "$APP/manager.py"|cut -d' ' -f1)" == "$EXPECTED_BASE" ]] || { echo 'STOP: installed Manager differs from reviewed 1.3.22; no changes'; sha256sum "$APP/manager.py"; exit 1; }
[[ -f "$APP/awg_panel.py" && ! -L "$APP/awg_panel.py" && -f "$APP/awg_manager.py" && ! -L "$APP/awg_manager.py" && -d "$APP/vendor" && ! -L "$APP/vendor" ]] || { echo 'STOP: expected 1.3.22 dependencies missing'; exit 1; }
[[ "$(sha256sum "$APP/awg_panel.py" | cut -d' ' -f1)" == "$EXPECTED_PANEL" && "$(sha256sum "$APP/awg_manager.py" | cut -d' ' -f1)" == "$EXPECTED_BACKEND" ]] || { echo 'STOP: installed AWG code differs from reviewed 1.3.22; no changes'; exit 1; }
# Only this offline package's two reviewed source files may be replaced.
sha256sum -c SHA256SUMS.txt
# Read-only live compatibility: no private keys or peer configuration are printed.
[[ "$(docker inspect --format '{{.State.Running}}' amnezia-awg2)" == true ]] || { echo 'STOP: expected AWG container unavailable'; exit 1; }
docker exec amnezia-awg2 test -f /opt/amnezia/awg/awg0.conf
docker exec amnezia-awg2 test ! -L /opt/amnezia/awg/awg0.conf
docker exec amnezia-awg2 test ! -d /opt/amnezia/awg/.obhodus-manager-lock
docker exec amnezia-awg2 awg show awg0 public-key >/dev/null
docker exec amnezia-awg2 awg --version
systemctl is-active --quiet "$UNIT"
systemctl is-active --quiet ghostlane-mts.service
CORE_ID=$(systemctl show ghostlane-mts.service -p InvocationID --value)
KTALK_ID=''
if systemctl is-active --quiet obhodus-reserve-ktalk.service; then
    KTALK_ID=$(systemctl show obhodus-reserve-ktalk.service -p InvocationID --value)
fi
AWG_ID=$(docker inspect --format '{{.Id}} {{.State.StartedAt}}' amnezia-awg2)
AWG_SHA=$(docker exec amnezia-awg2 sha256sum /opt/amnezia/awg/awg0.conf | cut -d' ' -f1)
[[ "$CORE_ID" =~ ^[0-9a-f]{32}$ && "$CORE_ID" != 00000000000000000000000000000000 ]]
[[ "$AWG_SHA" =~ ^[0-9a-f]{64}$ ]]
RING_SHA=$(sha256sum "$STATE/keys.txt" | cut -d ' ' -f 1)
# Existing QR dependencies are used in-place; never install/download packages.
STAGE=$(mktemp -d)
trap 'rm -rf "$STAGE"' EXIT
cp -- "${FILES[@]}" "$STAGE/"
cp SHA256SUMS.txt "$STAGE/checksums"
python3 -m py_compile "$STAGE/"*.py
(cd "$APP"; PYTHONPATH="$APP/vendor" python3 - <<'PYQR'
from qrcode.image.pure import PyPNGImage
import qrcode,io
q=qrcode.QRCode();q.add_data('fixture');q.make(fit=True);b=io.BytesIO();q.make_image(image_factory=PyPNGImage).save(b)
assert b.getvalue().startswith(b'\x89PNG')
PYQR
)
[[ ! -L "$STATE/core-operation.lock" ]] || exit 1
exec 9>>"$STATE/core-operation.lock"
flock -w 15 -x 9
[[ ! -e "$STATE/core-trial.json" ]] || { echo 'STOP: core trial pending'; exit 1; }
[[ -d "$STATE/awg-manager" && ! -L "$STATE/awg-manager" && -f "$STATE/awg-manager/lock" && ! -L "$STATE/awg-manager/lock" ]] || { echo 'STOP: AWG state lock missing'; exit 1; }
exec 10>>"$STATE/awg-manager/lock"
flock -w 15 -x 10
# Prevent .23 writes during post-restart health validation, so rollback to .22
# never sees a state created with the new blocked-peer schema.
[[ ! -L "$STATE/awg-manager/upgrade.lock" ]] || exit 1
exec 11>>"$STATE/awg-manager/upgrade.lock"
flock -w 15 -x 11
[[ "$(sha256sum "$APP/manager.py" | cut -d' ' -f1)" == "$EXPECTED_BASE" && "$(sha256sum "$APP/awg_panel.py" | cut -d' ' -f1)" == "$EXPECTED_PANEL" && "$(sha256sum "$APP/awg_manager.py" | cut -d' ' -f1)" == "$EXPECTED_BACKEND" ]] || { echo 'STOP: another deployment changed Manager'; exit 1; }

# No in-flight peer transaction can now survive the service stop.
docker exec amnezia-awg2 test ! -d /opt/amnezia/awg/.obhodus-manager-lock
[[ "$(docker exec amnezia-awg2 sha256sum /opt/amnezia/awg/awg0.conf | cut -d' ' -f1)" == "$AWG_SHA" ]] || { echo 'STOP: AWG configuration changed before upgrade'; exit 1; }

BACKUP=$(mktemp -d /root/obhodus-manager-backup.XXXXXX)
for f in "${FILES[@]}"; do
    if [[ -e "$APP/$f" ]]; then
        [[ -f "$APP/$f" && ! -L "$APP/$f" ]] || exit 1
        cp -a -- "$APP/$f" "$BACKUP/$f"
    fi
done
rollback() {
    rc=$?
    trap - EXIT HUP INT TERM
    if (( rc != 0 )); then
        systemctl stop "$UNIT" || true
        for f in "${FILES[@]}"; do
            if [[ -f "$BACKUP/$f" ]]; then cp -a -- "$BACKUP/$f" "$APP/$f" || rc=1
            else rm -f -- "$APP/$f" || rc=1; fi
        done
        if [[ -e /proc/$$/fd/10 ]]; then flock -u 10 || true; fi
        systemctl restart "$UNIT" || echo 'Manager restart failed; restore backup via SSH' >&2
        echo "Previous Manager restored: $BACKUP" >&2
    fi
    rm -rf "$STAGE"
    exit "$rc"
}
trap rollback EXIT
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM
systemctl stop "$UNIT"
# The service is quiesced. Recheck all unrelated state before replacing code.
[[ "$(sha256sum "$STATE/keys.txt" | cut -d ' ' -f 1)" == "$RING_SHA" ]]
for f in "${FILES[@]}"; do
    tmp=$(mktemp "$APP/.manager-deploy.XXXXXX")
    install -m 0644 "$STAGE/$f" "$tmp"
    mv -T -- "$tmp" "$APP/$f"
done
flock -u 10
exec 10>&-
systemctl restart "$UNIT"
python3 - <<'PY'
import base64,json,time,urllib.request
from pathlib import Path
token=base64.b64encode(('admin:'+Path('/var/lib/obhodus-manager/password').read_text().strip()).encode()).decode()
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
def fetch(path):
    req=urllib.request.Request('http://127.0.0.1:8790/'+path,headers={'Authorization':'Basic '+token})
    with opener.open(req,timeout=12) as r: return r.read()
for attempt in range(10):
    try:
        assert 'Manager 1.3.23 · МТС / Толк / AmneziaWG'.encode() in fetch('')
        assert json.loads(fetch('?view=manifest'))['display']=='standalone'
        snapshot=json.loads(fetch('?view=snapshot'))
        assert 'transports' in snapshot['live'] and 'widths' in snapshot['history']
        awg=json.loads(fetch('?view=awg-status'))
        assert awg['ready'] and not awg['locked'] and awg['qr']
        break
    except (OSError,ValueError,AssertionError,KeyError):
        if attempt==9: raise SystemExit('Authenticated Manager/AWG read-only health check failed')
        time.sleep(1)
PY
systemctl is-active --quiet ghostlane-mts.service
[[ "$(systemctl show ghostlane-mts.service -p InvocationID --value)" == "$CORE_ID" ]]
[[ "$(sha256sum "$STATE/keys.txt" | cut -d ' ' -f 1)" == "$RING_SHA" ]]
if [[ -n "$KTALK_ID" ]]; then
    systemctl is-active --quiet obhodus-reserve-ktalk.service
    [[ "$(systemctl show obhodus-reserve-ktalk.service -p InvocationID --value)" == "$KTALK_ID" ]]
fi
[[ "$(docker inspect --format '{{.Id}} {{.State.StartedAt}}' amnezia-awg2)" == "$AWG_ID" ]]
[[ "$(docker exec amnezia-awg2 sha256sum /opt/amnezia/awg/awg0.conf | cut -d' ' -f1)" == "$AWG_SHA" ]]
(cd "$APP"; sha256sum -c "$STAGE/checksums")
trap - EXIT HUP INT TERM
flock -u 11
exec 11>&-
rm -rf "$STAGE"
echo "MANAGER 1.3.23 READY; backup: $BACKUP"
echo 'AWG, RTC, existing configuration and access keys were not changed.'
