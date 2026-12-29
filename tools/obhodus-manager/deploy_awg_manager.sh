#!/usr/bin/env bash
# Execute from a checksum-verified reviewed 1.3.21 source package.
# Only replaces Manager code; never restarts AWG or the RTC services.
set -Eeuo pipefail
umask 077
cd -- "$(dirname -- "$0")"
APP=/opt/obhodus-manager
STATE=/var/lib/obhodus-manager
UNIT=obhodus-manager.service
FILES=(manager.py awg_manager.py awg_panel.py)
EXPECTED_BASE='18ef085574c1a92095dbfd0a8bc90f8da78280dd2a2bcb14e65b7dab0937284e'
[[ $EUID -eq 0 ]] || { echo 'Run as root'; exit 1; }
[[ -d "$APP" && ! -L "$APP" && -d "$STATE" && ! -L "$STATE" ]] || { echo 'Existing Manager not found'; exit 1; }
[[ -f "$APP/manager.py" && ! -L "$APP/manager.py" && -f "$STATE/password" && ! -L "$STATE/password" ]] || exit 1
[[ "$(sha256sum "$APP/manager.py"|cut -d' ' -f1)" == "$EXPECTED_BASE" ]] || { echo 'STOP: installed Manager differs from reviewed 1.3.20; no changes'; sha256sum "$APP/manager.py"; exit 1; }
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
# Verify complete offline QR wheels. No pip or APT dependency installs on VPS.
(
 cd qr-wheels
 printf '%s\n' '4a43e969b8f5aaafb2a415536c1a8ec7e341cd6a3f957fd5b5f32a4cfeed902c  pypng-0.20220715.0-py3-none-any.whl' '16e64e0716c14960108e85d853062c9e8bba5ca8252c0b4d0231b9df4060ff4f  qrcode-8.2-py3-none-any.whl' | sha256sum -c -
)
STAGE=$(mktemp -d)
trap 'rm -rf "$STAGE"' EXIT
mkdir "$STAGE/vendor"
cp -- "${FILES[@]}" "$STAGE/"
python3 - "$STAGE/vendor" <<'PY'
from pathlib import Path
import sys,zipfile
dst=Path(sys.argv[1])
for whl in Path('qr-wheels').glob('*.whl'):
    with zipfile.ZipFile(whl) as z:
        for i in z.infolist():
            p=Path(i.filename)
            if p.is_absolute() or '..' in p.parts or '.data' in p.parts: raise SystemExit('Unsafe wheel layout')
            if i.is_dir(): continue
            target=dst/p
            if target.exists(): raise SystemExit('Overlapping wheel file')
            target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes(z.read(i))
PY
python3 -m py_compile "$STAGE/"*.py
(cd "$STAGE"; python3 - <<'PY'
import awg_manager
from qrcode.image.pure import PyPNGImage
import qrcode,io
q=qrcode.QRCode();q.add_data('fixture');q.make(fit=True);b=io.BytesIO();q.make_image(image_factory=PyPNGImage).save(b)
assert b.getvalue().startswith(b'\x89PNG')
PY
)
[[ ! -L "$STATE/core-operation.lock" ]] || exit 1
exec 9>>"$STATE/core-operation.lock"
flock -w 15 -x 9
[[ ! -e "$STATE/core-trial.json" ]] || { echo 'STOP: core trial pending'; exit 1; }
[[ ! -e "$APP/vendor" ]] || { echo 'STOP: existing vendor directory; no changes'; exit 1; }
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
        rm -rf -- "$APP/vendor"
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
cp -R "$STAGE/vendor" "$APP/vendor"
# Private runtime, no writable third-party modules for unprivileged users.
find "$APP/vendor" -type d -exec chmod 0755 {} +
find "$APP/vendor" -type f -exec chmod 0644 {} +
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
        assert 'Manager 1.3.21 · МТС / Толк / AmneziaWG'.encode() in fetch('')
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
trap - EXIT HUP INT TERM
rm -rf "$STAGE"
echo "MANAGER 1.3.21 READY; backup: $BACKUP"
echo 'AWG, RTC, existing configuration and access keys were not changed.'
