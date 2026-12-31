#!/usr/bin/env bash
# Execute from a checksum-verified reviewed 1.3.33 source package.
# Only replaces Manager code; never restarts AWG or the RTC services.
set -Eeuo pipefail
umask 077
unset PYTHONOPTIMIZE PYTHONPATH PYTHONHOME
cd -- "$(dirname -- "$0")"
APP=/opt/obhodus-manager
STATE=/var/lib/obhodus-manager
UNIT=obhodus-manager.service
FILES=(manager.py awg_panel.py awg_manager.py paired_access.py paired_panel.py)
EXPECTED_BASE23='5cb6fdf65fd96fc2f8d516b4acd6ec8f37e936de599bb927bf268e4b0a9aa639'
EXPECTED_PANEL23='ca1ce3a74b9883653ae54f62b28333fbf7750f5d28346266a6c147752abc8a87'
EXPECTED_BACKEND23='0ed0015401a1e7d6579654ee605e144f099598e73c9ad9e7299042043d23b2e6'
EXPECTED_BASE24='dd972b8f5048f22c0cdbfc5c9fe2e1747fdc09dbcfd13a2f8fa39ca118db6eb6'
EXPECTED_PANEL24='a02965a376252c7300f51efa108863bfef3f9756ef571858a305debb0a13c044'
EXPECTED_BACKEND24='8fe850af6552c4470b71049599774ebcee3687e27f2f3949c836f23913990145'
EXPECTED_PAIRACCESS24='3fb6d681160c5947c8fef802d8be88785a6522f9175e183d7d3a1a82a46d8f05'
EXPECTED_PAIRPANEL24='6ea410c3690bb53dc9d714e37ad0316bb84e9ebe682f10b68551dce53350e549'
EXPECTED_BASE25='8bd369bfa50800d5221f2c7e49b942ff493d9042ffa8bb0474ac779176699f17'
EXPECTED_PANEL25='f548e6ad67698bbd274af32fba8d43bbe8358ea01d1254804cd67c7399f55e9f'
EXPECTED_BACKEND25='05b1d8a74068344663b34f37d83100c31b37786abf6eff4d8e94cca8c16d8dd0'
EXPECTED_PAIRACCESS25='3fb6d681160c5947c8fef802d8be88785a6522f9175e183d7d3a1a82a46d8f05'
EXPECTED_PAIRPANEL25='93290f46da8947f9124091841c6a224c0ac86cb14d109c50048d78d8bba48dab'
EXPECTED_BASE26='412b539f470474816a4008c27059755b169e48d3d1143e23c51757ae6977c79a'
EXPECTED_PANEL26='9fc56b16f230fd5ffb9d5b9bb9e3deed9fef768faf5b517a31c9f49b05248875'
EXPECTED_BACKEND26='0f1f20ef5c71dca50bfddda10b5515bac0b646af85019fd6588fe58ca8145289'
EXPECTED_PAIRACCESS26='3fb6d681160c5947c8fef802d8be88785a6522f9175e183d7d3a1a82a46d8f05'
EXPECTED_PAIRPANEL26='6c10bf4ee24ba187bdd93e916ea922c14c9245eba8189849dc3512c1aed80d5d'
EXPECTED_BASE27='6a21685cd1ab379e0ee2db7bf7d86316c54de001d9949512cd60235e14c8ca25'
EXPECTED_PANEL27='9fc56b16f230fd5ffb9d5b9bb9e3deed9fef768faf5b517a31c9f49b05248875'
EXPECTED_BACKEND27='922eb348faba7064c53f8df3666b6cc164643a062ba540054cf1738a5121b9cc'
EXPECTED_PAIRACCESS27='c730768ff67bc2b623e4494152d0b74b5116863a84ffa1645615e4e5587f52b7'
EXPECTED_PAIRPANEL27='9cb5a2ee7c876d47fefaa00fde3d2332ef7a8ed8d85a2ed51ed60eedcd9bc4ff'
EXPECTED_BASE28='8eaf234881e09905e56d5ed4a70dc732b1341b53cdd9780b95fa50390e1b23b4'
EXPECTED_PANEL28='9fc56b16f230fd5ffb9d5b9bb9e3deed9fef768faf5b517a31c9f49b05248875'
EXPECTED_BACKEND28='922eb348faba7064c53f8df3666b6cc164643a062ba540054cf1738a5121b9cc'
EXPECTED_PAIRACCESS28='c730768ff67bc2b623e4494152d0b74b5116863a84ffa1645615e4e5587f52b7'
EXPECTED_PAIRPANEL28='d5ba37342c0928986a0427065012306aeb734c402144325dc5816e7d04bab2fa'
EXPECTED_BASE29='de699e9a00db70ba8e775e67165e3fe5839bedceaa3a13f250d221bd713a152a'
EXPECTED_PANEL29='b1c3babbe0c4a38c065a0fd74b3eb29ce7b25b45cfbae260eaadf423293219d4'
EXPECTED_BACKEND29='922eb348faba7064c53f8df3666b6cc164643a062ba540054cf1738a5121b9cc'
EXPECTED_PAIRACCESS29='c730768ff67bc2b623e4494152d0b74b5116863a84ffa1645615e4e5587f52b7'
EXPECTED_PAIRPANEL29='ed29da78a8ba7fffd3899227c3bdb11901d803505d3855c65c524d50429182ec'
EXPECTED_BASE30='1e476098ed91ba629a70ad2b358ced495abf91f918fff2b1ba3ad5ffcc6cb6a3'
EXPECTED_PANEL30='b1c3babbe0c4a38c065a0fd74b3eb29ce7b25b45cfbae260eaadf423293219d4'
EXPECTED_BACKEND30='922eb348faba7064c53f8df3666b6cc164643a062ba540054cf1738a5121b9cc'
EXPECTED_PAIRACCESS30='13258700e44e989b2c219316cc8b5af34baadbaa16eb08ce4b8ecdee67952b28'
EXPECTED_PAIRPANEL30='21c0bc8c3a4ce91a1351c6ddbfaf61f80962d894e1a060e2e49401dea56419ab'
EXPECTED_BASE31='8113007307f899af7a5e9bf80e4123b36201a9c01382c26927245696021d23b5'
EXPECTED_PANEL31='b1c3babbe0c4a38c065a0fd74b3eb29ce7b25b45cfbae260eaadf423293219d4'
EXPECTED_BACKEND31='922eb348faba7064c53f8df3666b6cc164643a062ba540054cf1738a5121b9cc'
EXPECTED_PAIRACCESS31='05a7d88e9e90089a49c02751500c3297657090f0511826859a9dccffa7e08d5c'
EXPECTED_PAIRPANEL31='f3ee75c41d011a80e45b24c4bbe61828496e805ed097108d667af71a2cc89633'
EXPECTED_BASE32='e07266747ad7b907a9b176b47e45cb81e96b30fb26a90081e9f03edcfb99fbf8'
EXPECTED_PANEL32='b1c3babbe0c4a38c065a0fd74b3eb29ce7b25b45cfbae260eaadf423293219d4'
EXPECTED_BACKEND32='2d1904861da0f844ddf92c08aec810b4ff24afc7d384534afce5746c12d584f7'
EXPECTED_PAIRACCESS32='10402e026a22d357b6340442379d3676320af5f1098810374c1242799d65b3a7'
EXPECTED_PAIRPANEL32='ebbddc5d2f75d779b2e2ff9f066adea2f6ddd4978017e1d3cad9d9cabd166d5d'
[[ $EUID -eq 0 ]] || { echo 'Run as root'; exit 1; }
[[ -d "$APP" && ! -L "$APP" && -d "$STATE" && ! -L "$STATE" ]] || { echo 'Existing Manager not found'; exit 1; }
[[ -f "$APP/manager.py" && ! -L "$APP/manager.py" && -f "$STATE/password" && ! -L "$STATE/password" ]] || exit 1
[[ -f "$APP/awg_panel.py" && ! -L "$APP/awg_panel.py" && -f "$APP/awg_manager.py" && ! -L "$APP/awg_manager.py" && -d "$APP/vendor" && ! -L "$APP/vendor" ]] || { echo 'STOP: expected Manager dependencies missing'; exit 1; }
file_sha() { [[ ! -L "$1" ]] || return 1; if [[ -f "$1" ]]; then sha256sum "$1" | cut -d' ' -f1; elif [[ ! -e "$1" ]]; then echo absent; else return 1; fi; }
base_version() {
    local m p b pa pp pairs
    m=$(file_sha "$APP/manager.py") && p=$(file_sha "$APP/awg_panel.py") && b=$(file_sha "$APP/awg_manager.py") && pa=$(file_sha "$APP/paired_access.py") && pp=$(file_sha "$APP/paired_panel.py") && pairs=$(file_sha "$STATE/paired-users.json") || return 1
    if [[ "$m" == "$EXPECTED_BASE23" && "$p" == "$EXPECTED_PANEL23" && "$b" == "$EXPECTED_BACKEND23" && "$pa" == absent && "$pp" == absent && "$pairs" == absent ]]; then echo 1.3.23
    elif [[ "$m" == "$EXPECTED_BASE24" && "$p" == "$EXPECTED_PANEL24" && "$b" == "$EXPECTED_BACKEND24" && "$pa" == "$EXPECTED_PAIRACCESS24" && "$pp" == "$EXPECTED_PAIRPANEL24" ]]; then echo 1.3.24
    elif [[ "$m" == "$EXPECTED_BASE25" && "$p" == "$EXPECTED_PANEL25" && "$b" == "$EXPECTED_BACKEND25" && "$pa" == "$EXPECTED_PAIRACCESS25" && "$pp" == "$EXPECTED_PAIRPANEL25" ]]; then echo 1.3.25
    elif [[ "$m" == "$EXPECTED_BASE26" && "$p" == "$EXPECTED_PANEL26" && "$b" == "$EXPECTED_BACKEND26" && "$pa" == "$EXPECTED_PAIRACCESS26" && "$pp" == "$EXPECTED_PAIRPANEL26" ]]; then echo 1.3.26
    elif [[ "$m" == "$EXPECTED_BASE27" && "$p" == "$EXPECTED_PANEL27" && "$b" == "$EXPECTED_BACKEND27" && "$pa" == "$EXPECTED_PAIRACCESS27" && "$pp" == "$EXPECTED_PAIRPANEL27" ]]; then echo 1.3.27
    elif [[ "$m" == "$EXPECTED_BASE28" && "$p" == "$EXPECTED_PANEL28" && "$b" == "$EXPECTED_BACKEND28" && "$pa" == "$EXPECTED_PAIRACCESS28" && "$pp" == "$EXPECTED_PAIRPANEL28" ]]; then echo 1.3.28
    elif [[ "$m" == "$EXPECTED_BASE29" && "$p" == "$EXPECTED_PANEL29" && "$b" == "$EXPECTED_BACKEND29" && "$pa" == "$EXPECTED_PAIRACCESS29" && "$pp" == "$EXPECTED_PAIRPANEL29" ]]; then echo 1.3.29
    elif [[ "$m" == "$EXPECTED_BASE30" && "$p" == "$EXPECTED_PANEL30" && "$b" == "$EXPECTED_BACKEND30" && "$pa" == "$EXPECTED_PAIRACCESS30" && "$pp" == "$EXPECTED_PAIRPANEL30" ]]; then echo 1.3.30
    elif [[ "$m" == "$EXPECTED_BASE31" && "$p" == "$EXPECTED_PANEL31" && "$b" == "$EXPECTED_BACKEND31" && "$pa" == "$EXPECTED_PAIRACCESS31" && "$pp" == "$EXPECTED_PAIRPANEL31" ]]; then echo 1.3.31
    elif [[ "$m" == "$EXPECTED_BASE32" && "$p" == "$EXPECTED_PANEL32" && "$b" == "$EXPECTED_BACKEND32" && "$pa" == "$EXPECTED_PAIRACCESS32" && "$pp" == "$EXPECTED_PAIRPANEL32" ]]; then echo 1.3.32
    else return 1; fi
}
manager_health() {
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
        assert 'Manager 1.3.33 · МТС / Толк / AmneziaWG'.encode() in fetch('')
        assert json.loads(fetch('?view=manifest'))['display']=='standalone'
        snapshot=json.loads(fetch('?view=snapshot'))
        assert 'transports' in snapshot['live'] and 'widths' in snapshot['history']
        awg=json.loads(fetch('?view=awg-status'))
        assert awg['ready'] and not awg['locked'] and awg['qr']
        paired=json.loads(fetch('?view=paired-status'))
        assert isinstance(paired['users'],list) and paired['wifi']['ready']
        break
    except (OSError,ValueError,AssertionError,KeyError):
        if attempt==9: raise SystemExit('Authenticated Manager/AWG read-only health check failed')
        time.sleep(1)
PY
}
sha256sum -c SHA256SUMS.txt
if (cd "$APP"; sha256sum --quiet -c -) < SHA256SUMS.txt 2>/dev/null; then
    systemctl is-active --quiet "$UNIT"
    manager_health
    echo "MANAGER 1.3.33 READY (уже установлен)"
    exit 0
fi
BASE_VERSION=$(base_version) || { echo 'STOP: установленная версия не совпадает с проверенной 1.3.23, 1.3.24, 1.3.25, 1.3.26, 1.3.27, 1.3.28, 1.3.29, 1.3.30, 1.3.31 или 1.3.32; изменений нет'; exit 1; }
echo "Обновление Manager $BASE_VERSION → 1.3.33"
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
[[ -d "$STATE/awg-manager" && ! -L "$STATE/awg-manager" && -f "$STATE/awg-manager/lock" && ! -L "$STATE/awg-manager/lock" ]] || { echo 'STOP: AWG state lock missing'; exit 1; }
# Match runtime lock ordering: upgrade fence first, then core/AWG mutation locks.
[[ ! -L "$STATE/awg-manager/upgrade.lock" ]] || exit 1
exec 11>>"$STATE/awg-manager/upgrade.lock"
flock -w 15 -x 11
[[ ! -L "$STATE/core-operation.lock" ]] || exit 1
exec 9>>"$STATE/core-operation.lock"
flock -w 15 -x 9
[[ ! -e "$STATE/core-trial.json" ]] || { echo 'STOP: core trial pending'; exit 1; }
exec 10>>"$STATE/awg-manager/lock"
flock -w 15 -x 10
[[ "$(base_version)" == "$BASE_VERSION" ]] || { echo 'STOP: другой процесс обновил Manager'; exit 1; }
CLIENT_SHA=$(file_sha "$STATE/awg-manager/clients.json")
PAIR_SHA=$(file_sha "$STATE/paired-users.json")
DELETE_SHA=$(file_sha "$STATE/paired-deletions.json")
RECEIPT_SHA=$(file_sha "$STATE/paired-receipts.json")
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
# Offline, root-only backup. Never replay a credential snapshot automatically.
mkdir -m 700 "$BACKUP/state"
for name in keys.txt apply.json paired-users.json paired-deletions.json paired-receipts.json awg-manager/clients.json; do
    [[ ! -L "$STATE/$name" ]] || exit 1
    if [[ -f "$STATE/$name" ]]; then
        install -D -m 0600 "$STATE/$name" "$BACKUP/state/$name"
    fi
done
(cd "$BACKUP"; sha256sum ./*.py > previous.sha256)
cp "$STAGE/checksums" "$BACKUP/installed.sha256"
cat > "$BACKUP/rollback.sh" <<'UNDO'
#!/usr/bin/env bash
# Restore exactly the previous Manager executable files. Keep all current access state.
set -Eeuo pipefail
umask 077
unset PYTHONOPTIMIZE PYTHONPATH PYTHONHOME
cd -- "$(dirname -- "$0")"
[[ $EUID -eq 0 ]] || exit 1
APP=/opt/obhodus-manager
STATE=/var/lib/obhodus-manager
UNIT=obhodus-manager.service
FILES=(manager.py awg_panel.py awg_manager.py paired_access.py paired_panel.py)
[[ -d "$APP" && ! -L "$APP" && -d "$STATE" && ! -L "$STATE" && ! -L "$STATE/awg-manager" ]] || exit 1
for f in awg-manager/upgrade.lock core-operation.lock awg-manager/lock; do [[ -f "$STATE/$f" && ! -L "$STATE/$f" ]] || exit 1; done
exec 11>>"$STATE/awg-manager/upgrade.lock"; flock -w 15 -x 11
exec 9>>"$STATE/core-operation.lock"; flock -w 15 -x 9
exec 10>>"$STATE/awg-manager/lock"; flock -w 15 -x 10
[[ ! -e "$STATE/core-trial.json" ]] || exit 1
sha256sum --quiet -c previous.sha256
(cd "$APP"; sha256sum --quiet -c -) < installed.sha256 || { echo 'STOP: версия панели уже изменилась'; exit 1; }
for f in "${FILES[@]}"; do [[ ! -L "$f" && ! -L "$APP/$f" ]] || exit 1; done
if [[ ! -f paired_access.py && -e "$STATE/paired-users.json" ]] || { [[ -e "$STATE/paired-deletions.json" ]] && ! grep -q '^def deletions(' paired_access.py; }; then
    echo 'STOP: старая панель не поддерживает новые записи'; exit 1
fi
saved=$(mktemp -d)
for f in "${FILES[@]}"; do cp -a -- "$APP/$f" "$saved/$f"; done
restore_current() {
    rc=$?
    trap - EXIT INT TERM HUP
    if (( rc != 0 )); then
        systemctl stop "$UNIT" || true
        for f in "${FILES[@]}"; do cp -a -- "$saved/$f" "$APP/$f"; done
        systemctl restart "$UNIT" || true
        echo 'Откат не прошёл. Возвращены файлы новой версии.' >&2
    fi
    rm -rf -- "$saved"
    exit "$rc"
}
trap restore_current EXIT
trap 'exit 1' INT TERM HUP
systemctl stop "$UNIT"
for f in "${FILES[@]}"; do
    if [[ -f "$f" ]]; then
        tmp=$(mktemp "$APP/.manager-rollback.XXXXXX")
        cp -a -- "$f" "$tmp"; mv -T -- "$tmp" "$APP/$f"
    else
        rm -f -- "$APP/$f"
    fi
done
(cd "$APP"; sha256sum --quiet -c -) < previous.sha256
flock -u 10
systemctl restart "$UNIT"
systemctl is-active --quiet "$UNIT"
python3 - <<'PY'
import base64,json,time,urllib.request
from pathlib import Path
token=base64.b64encode(('admin:'+Path('/var/lib/obhodus-manager/password').read_text().strip()).encode()).decode()
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
req=urllib.request.Request('http://127.0.0.1:8790/',headers={'Authorization':'Basic '+token})
for attempt in range(10):
    try:
        with opener.open(req,timeout=10) as res:
            if 'Обходус Manager'.encode() in res.read():break
    except OSError:pass
    time.sleep(1)
else:raise SystemExit('Проверка отката не пройдена')
PY
echo 'Предыдущая версия Manager запущена. Доступы не изменены.'
UNDO
chmod 0700 "$BACKUP/rollback.sh"
bash -n "$BACKUP/rollback.sh"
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
        if (cd "$APP"; sha256sum --quiet -c -) < "$BACKUP/previous.sha256" && systemctl is-active --quiet "$UNIT"; then
            echo "Previous Manager restored: $BACKUP" >&2
        else
            echo "STOP: previous Manager could not be verified. Backup: $BACKUP" >&2
        fi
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
systemctl is-active --quiet "$UNIT"
manager_health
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
[[ "$(file_sha "$STATE/awg-manager/clients.json")" == "$CLIENT_SHA" && "$(file_sha "$STATE/paired-users.json")" == "$PAIR_SHA" && "$(file_sha "$STATE/paired-deletions.json")" == "$DELETE_SHA" && "$(file_sha "$STATE/paired-receipts.json")" == "$RECEIPT_SHA" ]] || { echo 'STOP: состояние пользователей изменилось во время проверки'; exit 1; }
trap - EXIT HUP INT TERM
flock -u 11
exec 11>&-
rm -rf "$STAGE"
echo "MANAGER 1.3.33 READY; backup: $BACKUP"
printf 'Откат Manager при необходимости — bash %q\n' "$BACKUP/rollback.sh"
echo 'AWG, RTC, existing configuration and access keys were not changed.'
