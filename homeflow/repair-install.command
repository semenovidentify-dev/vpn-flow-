#!/bin/bash
set -euo pipefail
umask 077
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
HERE="$(cd "$(dirname "$0")" && pwd)"
STATE="$HOME/Library/Application Support/Home Flow"
APP="$HOME/Applications/Home Flow.app"
SRC="$HERE/Home Flow.host-bundle"
UI="$STATE/UI"
ID="media.semenov.homeflow"
BACKUPS="$STATE/Backups"
LAUNCHER="$HOME/Desktop/Открыть Home Flow.command"
MODE="${1:---install}"
[[ "$MODE" = --repair-access || "$MODE" = --install || "$MODE" = --check || "$MODE" = --check-update || "$MODE" = --local-sign || "$MODE" = --local-sign-check || "$MODE" = --finder-install || "$MODE" = --guided-install || "$MODE" = --local-sign-prepare ]] || { echo "Неизвестный режим."; exit 1; }
# Record rejected preflight attempts too, rather than leaving a stale success.
# --check is always read-only; never follow a state-directory or result symlink.
INSTALL_RESULT="$STATE/last-install-status.txt"
LOCK="$STATE/install.lock"
LOCK_HELD=0
BUILD_LABEL=unlabelled
record_result(){
 [ "$MODE" != --check ] && [ "$MODE" != --check-update ] && [ -d "$STATE" ] && [ ! -L "$STATE" ] && [ ! -L "$INSTALL_RESULT" ] || return 0
 # A rejected second installer must never overwrite the first one's result.
 if { [ -e "$LOCK" ] || [ -L "$LOCK" ]; } && [ "$LOCK_HELD" != 1 ]; then return 0; fi
 local report
 report="$(mktemp "$STATE/.install-result.XXXXXX")" || return 1
 if ! printf '%s\nbuild=%s\n' "$1" "$BUILD_LABEL" > "$report" || ! mv -f "$report" "$INSTALL_RESULT"; then
  rm -f "$report"; return 1
 fi
}
fail(){
 printf '\nHome Flow: %s\n' "$*" >&2
 if [ "${ROLLBACK:-0}" != 1 ]; then record_result "FAILED: $*" || true; fi
 exit 1
}
[ "$(uname -s)" = Darwin ] || fail "Требуется macOS."
[ "$(uname -m)" = arm64 ] || fail "Требуется Mac с Apple Silicon."
plist(){ /usr/libexec/PlistBuddy -c "Print $2" "$1/Contents/Info.plist" 2>/dev/null; }
known(){ [ -d "$1" ] && [ ! -L "$1" ] && [ "$(plist "$1" CFBundleIdentifier || true)" = "$ID" ]; }
compatible(){ known "$1" && [ "$(plist "$1" HomeFlowHostProtocol || true)" = 24.1 ] && [ -x "$1/Contents/MacOS/HomeFlow" ] && codesign --verify --deep --strict "$1" 2>/dev/null; }
digest(){ codesign -dv --verbose=4 "$1" 2>&1 | grep '^CDHash='; }
# Verify the sealed CI package before optional certificate signing.
# Never re-sign the installed host in place or strip app quarantine.
verify_package_host(){
 known "$1" && [ -f "$1/Contents/_CodeSignature/CodeResources" ] &&
 codesign --verify --deep --strict -R="identifier \"$ID\"" "$1"
}
signature_kind(){ codesign -dv --verbose=4 "$1" 2>&1; }
designated_requirement(){ codesign -d -r- "$1" 2>&1 | sed -nE 's/^(# )?designated => //p'; }

(cd "$HERE" && shasum -a 256 -c "Package.sha256") || fail "Архив повреждён."
if [ -f "$HERE/BUILD.txt" ] && grep -F '  BUILD.txt' "$HERE/Package.sha256" >/dev/null; then
 BUILD_LABEL="$(cat "$HERE/BUILD.txt")"
 [[ "$BUILD_LABEL" =~ ^CI-[0-9]+-[0-9a-f]{12}$ ]] || fail "Неверная метка сборки."
fi
printf 'Пакет: Home Flow V24 (%s)\n' "$BUILD_LABEL"
grep -Fq '<meta name="homeflow-host" content="24.1">' "$HERE/Voice UI.html" || fail "Интерфейс несовместим."
grep -Fq '<title>Home Flow 24.1</title>' "$HERE/Voice UI.html" || fail "Неверная версия интерфейса."
verify_package_host "$SRC" || fail "Подпись хоста в пакете не подтверждена. Ничего не установлено."
PACKAGE_HASH="$(digest "$SRC")"
LOCAL_ID=""
SIGN_DIR="$STATE/Signing"
SIGN_KC="$SIGN_DIR/HomeFlow.keychain-db"
SIGN_PIN="$SIGN_DIR/identity.sha1"
SIGN_TMP=""
SIGN_TOUCHED=0
# Explicit dedicated keychain. No fallback to the login keychain.
# A dedicated, non-account password is read with echo disabled and is never
# stored. security's password-taking CLI briefly receives it as an argument.
sign_limit(){ /usr/bin/perl -e 'alarm shift; exec @ARGV or die "exec failed: $!"' "$@"; }
# security create-keychain may add its new file to the user's search list.
# Remove only this new entry, preserving every other entry and its order.
detach_sign_keychain(){
 local row path found=0
 local -a keep=()
 while IFS= read -r row; do
  [ -n "$row" ] || continue
  path="$(printf '%s\n' "$row" | sed -E 's/^[[:space:]]*"//;s/"[[:space:]]*$//')"
  case "$path" in "$SIGN_KC"|"${SIGN_KC%-db}") found=1;; *) keep+=("$path");; esac
 done < <(security list-keychains -d user)
 if [ "$found" = 1 ]; then
  [ "${#keep[@]}" -gt 0 ] || return 1
  security list-keychains -d user -s "${keep[@]}" >/dev/null
 fi
}
prepare_local_identity(){
 local password confirm fresh=0 fingerprint answer p12_password
 [ ! -L "$SIGN_DIR" ] && [ ! -L "$SIGN_KC" ] && [ ! -L "$SIGN_PIN" ] || fail "Небезопасный путь отдельной связки."
 if [ -e "$SIGN_DIR" ]; then
  [ -d "$SIGN_DIR" ] && [ "$(stat -f %u "$SIGN_DIR")" = "$(id -u)" ] || fail "Неверный владелец папки подписи."
 else mkdir -m 700 "$SIGN_DIR" || fail "Не удалось создать папку подписи."; fi
 chmod 700 "$SIGN_DIR"
 if [ -e "$SIGN_KC" ]; then
  [ -f "$SIGN_KC" ] && [ -f "$SIGN_PIN" ] && [ "$(stat -f %u "$SIGN_KC")" = "$(id -u)" ] || fail "Отдельная связка не завершена или повреждена. Не создаю новый ключ поверх старого."
  printf '\nВведи пароль ОТДЕЛЬНОЙ связки Home Flow (не пароль Mac): ' >&2
  IFS= read -r -s password || fail "Ввод пароля отменён."
  printf '\n' >&2
 else
  [ ! -e "$SIGN_PIN" ] || fail "Прежняя связка отсутствует. Не меняю идентичность автоматически."
  if known "$APP" && ! signature_kind "$APP" | grep -Fx 'Signature=adhoc' >/dev/null; then fail "Установленная версия уже подписана сертификатом. Новая идентичность не создаётся автоматически."; fi
  fresh=1
  printf '\nПридумай НОВЫЙ пароль только для Home Flow (минимум 12 символов). Сохрани его у себя.\nПароль: ' >&2
  IFS= read -r -s password || fail "Ввод пароля отменён."
  printf '\nПовтори пароль: ' >&2
  IFS= read -r -s confirm || fail "Ввод пароля отменён."
  printf '\n' >&2
  [ "${#password}" -ge 12 ] && [ "$password" = "$confirm" ] || fail "Пароли не совпадают или короче 12 символов."
  unset confirm
  security create-keychain -p "$password" "$SIGN_KC" >/dev/null 2>&1 || fail "Не удалось создать отдельную связку."
  SIGN_TOUCHED=1
  detach_sign_keychain || fail "Не удалось отделить новую связку от списка поиска."
  [ -f "$SIGN_KC" ] && [ ! -L "$SIGN_KC" ] || fail "Не подтверждён файл отдельной связки."
 fi
 SIGN_TOUCHED=1
 security lock-keychain "$SIGN_KC" >/dev/null 2>&1 || fail "Не удалось закрыть отдельную связку перед проверкой."
 security unlock-keychain -p "$password" "$SIGN_KC" >/dev/null 2>&1 || fail "Пароль отдельной связки Home Flow не подошёл. Старая версия не изменена."
 if [ "$fresh" = 1 ]; then
  SIGN_TMP="$(mktemp -d "$SIGN_DIR/.create.XXXXXX")" || fail "Не удалось создать временную папку."
  p12_password="$(openssl rand -hex 32)" || fail "Не удалось получить случайный пароль."
  export HF_P12_PASS="$p12_password"
  cat > "$SIGN_TMP/cert.cnf" <<'CERT'
[req]
distinguished_name=dn
prompt=no
x509_extensions=ext
[dn]
CN=Home Flow Isolated Signing
[ext]
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature
extendedKeyUsage=codeSigning
CERT
  openssl req -new -x509 -newkey rsa:3072 -sha256 -days 1825 -config "$SIGN_TMP/cert.cnf" -keyout "$SIGN_TMP/key.pem" -out "$SIGN_TMP/cert.pem" -passout env:HF_P12_PASS >/dev/null 2>&1 || fail "Не удалось создать локальный сертификат."
  openssl pkcs12 -export -inkey "$SIGN_TMP/key.pem" -in "$SIGN_TMP/cert.pem" -out "$SIGN_TMP/identity.p12" -passin env:HF_P12_PASS -passout env:HF_P12_PASS -keypbe PBE-SHA1-3DES -certpbe PBE-SHA1-3DES -macalg sha1 >/dev/null 2>&1 || fail "Не удалось подготовить зашифрованный импорт."
  security import "$SIGN_TMP/identity.p12" -k "$SIGN_KC" -f pkcs12 -P "$p12_password" -T /usr/bin/codesign >/dev/null 2>&1 || fail "Не удалось импортировать ключ в отдельную связку."
  unset HF_P12_PASS p12_password
  rm -f "$SIGN_TMP/key.pem" "$SIGN_TMP/identity.p12"
  fingerprint="$(openssl x509 -in "$SIGN_TMP/cert.pem" -noout -fingerprint -sha1 | sed 's/^[^=]*=//;s/://g')"
  [[ "$fingerprint" =~ ^[0-9A-Fa-f]{40}$ ]] || fail "Не определён отпечаток нового сертификата."
  printf '%s\n' "$fingerprint" > "$SIGN_PIN"
  chmod 600 "$SIGN_PIN"
 fi
 # Apply only to the dedicated signing keychain. Repeat permits recovery
 # if initial import succeeded but ACL setup was interrupted.
 security set-key-partition-list -S apple-tool:,apple: -s -k "$password" "$SIGN_KC" >/dev/null 2>&1 || fail "Не удалось разрешить codesign доступ к отдельному ключу."
 unset password
 fingerprint="$(cat "$SIGN_PIN")"
 [[ "$fingerprint" =~ ^[0-9A-Fa-f]{40}$ ]] || fail "Повреждён отпечаток сертификата."
 if [ -z "$SIGN_TMP" ]; then SIGN_TMP="$(mktemp -d "$SIGN_DIR/.verify.XXXXXX")"; fi
 security find-certificate -c "Home Flow Isolated Signing" -p "$SIGN_KC" > "$SIGN_TMP/public.pem" || fail "Сертификат в отдельной связке не найден."
 [ "$(openssl x509 -in "$SIGN_TMP/public.pem" -noout -fingerprint -sha1 | sed 's/^[^=]*=//;s/://g')" = "$fingerprint" ] || fail "Сертификат отличается от сохранённой идентичности."
 # Creation and trust are separate phases. No trust change in an installer
 # or unattended test; the platform requires explicit GUI authentication.
 if [ "$MODE" = --local-sign-prepare ]; then
  [ ! -L "$SIGN_DIR/public.pem" ] || fail "Небезопасный путь открытого сертификата."
  install -m 600 "$SIGN_TMP/public.pem" "$SIGN_DIR/public.pem"
  record_result "CHECK: отдельная связка подготовлена; доверие и подпись не проверены"
  printf 'Подготовлена отдельная связка. Открытый сертификат: %s\nДоверие не изменялось. Приложение не изменено.\n' "$SIGN_DIR/public.pem"
  exit 0
 fi
 if ! security find-identity -v -p codesigning "$SIGN_KC" | awk '/ "Home Flow Isolated Signing"[[:space:]]*$/ {print $2}' | grep -Fxi "$fingerprint" >/dev/null; then
  fail "Сертификат не имеет доверия Code Signing. Установка остановлена до изменения приложения. Используй вариант без пароля или отдельно согласуй системное доверие."
 fi
 LOCAL_ID="$(security find-identity -v -p codesigning "$SIGN_KC" | awk '/ "Home Flow Isolated Signing"[[:space:]]*$/ {print $2}')"
 [[ "$LOCAL_ID" =~ ^[0-9A-Fa-f]{40}$ ]] && [ "$LOCAL_ID" = "$fingerprint" ] || fail "В отдельной связке не подтверждена ровно одна ожидаемая identity."
 LOCAL_REQUIREMENT="identifier \"$ID\" and certificate leaf = H\"$LOCAL_ID\""
}
# BEGIN PERMISSION TRANSITION POLICY
permission_snapshot_valid(){
 case "$2" in granted|denied) ;; *) return 1;; esac
 case "$1:$3" in granted:pass|denied:not_granted) return 0;; *) return 1;; esac
}
permission_transition_allowed(){
 permission_snapshot_valid "$1" "$2" "$3" || return 1
 case "$4" in yes|no) ;; *) return 1;; esac
 if [ "$1" = granted ] || [ "$2" = granted ]; then
  [ "$4" = yes ] || return 1
 fi
}
permission_preserved(){
 permission_snapshot_valid "$1" "$2" "$3" || return 1
 permission_snapshot_valid "$4" "$5" "$6" || return 1
 [ "$1" != granted ] || [ "$4" = granted ] || return 1
 [ "$2" != granted ] || [ "$5" = granted ] || return 1
}
# END PERMISSION TRANSITION POLICY
require_permission_snapshot(){
 [ -f "$HERE/Permission Snapshot.command" ] && [ ! -L "$HERE/Permission Snapshot.command" ] &&
 grep -F '  Permission Snapshot.command' "$HERE/Package.sha256" >/dev/null
}
read_permission_snapshot(){
 local result
 result="$(/bin/bash "$HERE/Permission Snapshot.command")" || return 1
 SNAP_AX="$(printf '%s\n' "$result" | sed -n 's/^accessibility=//p')"
 SNAP_SCREEN="$(printf '%s\n' "$result" | sed -n 's/^screen_capture=//p')"
 SNAP_PROBE="$(printf '%s\n' "$result" | sed -n 's/^accessibility_probe=//p')"
 permission_snapshot_valid "$SNAP_AX" "$SNAP_SCREEN" "$SNAP_PROBE"
}
signature_compatible(){
 local prior candidate
 prior="$(designated_requirement "$1")" || return 1
 candidate="$(designated_requirement "$2")" || return 1
 [ -n "$prior" ] && [ -n "$candidate" ] &&
 codesign --verify --deep --strict -R="$prior" "$2" 2>/dev/null &&
 codesign --verify --deep --strict -R="$candidate" "$1" 2>/dev/null
}
if [ "$MODE" = --check ] || [ "$MODE" = --check-update ]; then
 known "$SRC" || fail "В архиве отсутствует корректный хост."
 test "$(plist "$SRC" HomeFlowHostProtocol)" = 24.1
 file "$SRC/Contents/MacOS/HomeFlow" | grep -E 'Mach-O.*arm64'
 bash -n "$HERE/Открыть Home Flow.command"
 printf 'Проверка пакета успешна. Ничего не установлено.\n'
 if [ "$MODE" = --check-update ]; then
  compatible "$APP" || fail "Рабочий хост не найден в ~/Applications. Не обновляю другую копию."
  require_permission_snapshot || fail "Нет проверенного снимка разрешений."
  OLD_HASH="$(digest "$APP")" || fail "Не подтверждена прежняя подпись."
  read_permission_snapshot || fail "Не подтверждены живые разрешения или реальный AX-запрос. Открой рабочий Home Flow и проверь диагностику."
  [ "$(digest "$APP")" = "$OLD_HASH" ] || fail "Рабочий хост изменился во время проверки."
  DR_COMPATIBLE=no
  if signature_compatible "$APP" "$SRC"; then DR_COMPATIBLE=yes; fi
  printf 'accessibility=%s\nscreen_capture=%s\naccessibility_probe=%s\nsigning_requirement_compatible=%s\nautomation=unchecked\nmicrophone=browser_unchecked\n' "$SNAP_AX" "$SNAP_SCREEN" "$SNAP_PROBE" "$DR_COMPATIBLE"
  OLD_SIGN="$(signature_kind "$APP")" || fail "Прежняя подпись неизвестна."
  if ! printf '%s\n' "$OLD_SIGN" | grep -Fx 'Signature=adhoc' >/dev/null; then
   [ "$DR_COMPATIBLE" = yes ] || fail "Новая подпись не соответствует прежней сертификатной идентичности."
  fi
  permission_transition_allowed "$SNAP_AX" "$SNAP_SCREEN" "$SNAP_PROBE" "$DR_COMPATIBLE" || fail "Подпись кандидата не сохраняет требование рабочего хоста с выданными разрешениями. Обновление запрещено до совместимой подписи."
  printf 'Предварительные условия обновления подтверждены; сохранение разрешений при запуске ещё не доказано.\n'
 fi
 exit
fi
[ ! -L "$STATE" ] && [ ! -L "$UI" ] && [ ! -L "$APP" ] || fail "Обнаружена символическая ссылка в пути установки."
mkdir -p "$STATE"
STAGE=""; TMP=""; UI_BACKUP=""; APP_BACKUP=""
ROLLBACK=0; HOST_MOVED=0; HOST_PLACED=0; UI_CHANGED=0; HAD_APP=0
ROLLBACK_FILES_RESTORED=0; OLD_HOST_HASH=""; MODULE_PACKAGE=0; PRIOR_AX=unknown; PRIOR_SCREEN=unknown; PRIOR_PROBE=unknown
INSTALL_RESULT="$STATE/last-install-status.txt"
READY_REASON=initial
cleanup(){
 local status=$?
 trap - EXIT
 if [ "$status" -ne 0 ] && [ "$ROLLBACK" = 1 ]; then
  if ! rollback_install; then
   printf 'Автоматическое восстановление не завершено. Резерв хоста: %s; резерв интерфейса: %s.\n' "$APP_BACKUP" "$UI_BACKUP" >&2
   if [ "$ROLLBACK_FILES_RESTORED" = 1 ]; then
    record_result "FAILED: прежние файлы восстановлены, работа хоста или разрешения не подтверждены. Причина: $READY_REASON" || true
    printf 'Прежние файлы восстановлены, но запуск или прежние разрешения не подтверждены. Не сбрасывай TCC; проверь прежний Home Flow.\n' >&2
   else
    record_result "FAILED: восстановление не подтверждено. Причина: $READY_REASON" || true
   fi
   exit "$status"
  fi
  record_result "FAILED: V24 не установлена, предыдущие файлы восстановлены. Причина: $READY_REASON" || true
  printf '\nV24 НЕ УСТАНОВЛЕНА. Предыдущая версия восстановлена. Причина: %s\n' "$READY_REASON" >&2
 fi
 if [ "$SIGN_TOUCHED" = 1 ]; then security lock-keychain "$SIGN_KC" >/dev/null 2>&1 || true; fi
 unset HF_P12_PASS
 [ -z "$SIGN_TMP" ] || rm -rf "$SIGN_TMP"
 [ -z "$STAGE" ] || rm -rf "$STAGE"
 [ -z "$TMP" ] || rm -rf "$TMP"
 if [ "$LOCK_HELD" = 1 ]; then
  rm -f "$LOCK/owner.txt"
  rmdir "$LOCK" || printf 'Не удалось освободить блокировку установки: %s\n' "$LOCK" >&2
 fi
 exit "$status"
}
trap cleanup EXIT
trap 'READY_REASON="Установка прервана пользователем"; exit 130' INT
trap 'READY_REASON="Установка прервана"; exit 143' TERM
if [ "$MODE" = --guided-install ]; then
 # The launcher starts this worker with nohup and persistent private output.
 trap '' HUP
else
 trap 'READY_REASON="Окно Терминала закрыто"; exit 129' HUP
fi
# Atomic mkdir works with the stock macOS shell, unlike flock.
# Never reclaim a stale lock automatically: an interrupted transaction may
# have the only installed copy in Backups. Diagnose it without deleting.
if ! mkdir "$LOCK" 2>/dev/null; then
 fail "Установка уже выполняется или предыдущая была аварийно прервана. Запусти диагностику; не удаляй резервные файлы."
fi
LOCK_HELD=1
printf 'pid=%s\nbuild=%s\n' "$$" "$BUILD_LABEL" > "$LOCK/owner.txt"
mkdir -p "$UI" "$HOME/Applications" "$BACKUPS"
chmod 700 "$UI"
LAUNCHER_OK=1
if [ -L "$LAUNCHER" ] || { [ -e "$LAUNCHER" ] && ! grep -Fq 'HOME FLOW MANAGED LAUNCHER v1' "$LAUNCHER" 2>/dev/null; }; then
 LAUNCHER_OK=0
 printf 'Существующий ярлык не принадлежит Home Flow; оставляю без изменений.\n' >&2
fi
if [ -e "$APP" ] && ! known "$APP"; then fail "По пути установки находится другое приложение. Не изменяю его."; fi
[ ! -e "$APP" ] || HAD_APP=1
if [ "$HAD_APP" = 0 ] && grep -Fq '<meta name="homeflow-modules" content="1">' "$HERE/Voice UI.html"; then
 if [ -e "/Applications/Home Flow.app" ] || [ -L "/Applications/Home Flow.app" ] || pgrep -u "$(id -u)" -x HomeFlow >/dev/null || /usr/sbin/lsof -nP -iTCP:8766 -sTCP:LISTEN >/dev/null 2>&1; then
  fail "Обнаружена другая копия Home Flow или владелец порта 8766. Не заменяю и не останавливаю его."
 fi
fi
printf '\nHome Flow V24 audit\n'
REPLACE=0
if [ "$MODE" = --local-sign ] || [ "$MODE" = --local-sign-check ] || [ "$MODE" = --local-sign-prepare ]; then
 prepare_local_identity
fi
if [ -n "$LOCAL_ID" ]; then
 # Verify the original package seal, sign only a staging copy, then use
 # its actual signed hash. The user's private key stays in Keychain.
 STAGE="$(mktemp -d "$HOME/Applications/.homeflow-stage.XXXXXX")"
 NEW="$STAGE/Home Flow.app"
 ditto "$SRC" "$NEW"
 verify_package_host "$NEW" || fail "Подпись скопированного пакета не подтверждена."
 [ "$PACKAGE_HASH" = "$(digest "$NEW")" ] || fail "Копия пакета отличается от проверенного оригинала."
 sign_limit 60 /usr/bin/codesign --force --keychain "$SIGN_KC" --sign "$LOCAL_ID" --timestamp=none -r="designated => $LOCAL_REQUIREMENT" "$NEW" || fail "Локальная подпись не удалась. Прежняя версия не изменена."
 codesign --verify --deep --strict -R="$LOCAL_REQUIREMENT" "$NEW" || fail "Локальная подпись не прошла проверку. Прежняя версия не изменена."
 PACKAGE_HASH="$(digest "$NEW")"
 printf 'Локальная подпись временной копии подтверждена.\n'
 if [ "$MODE" = --local-sign-check ]; then
  record_result "CHECK: локальная подпись подтверждена; версия не изменена"
  printf 'Проверка отдельной связки успешна. Приложение не изменено.\n'; exit 0
 fi
fi
if compatible "$APP" && [ "$(digest "$APP")" = "$PACKAGE_HASH" ] && { [ -z "$LOCAL_ID" ] || codesign --verify --strict -R="$LOCAL_REQUIREMENT" "$APP"; }; then
 BEFORE="$(digest "$APP")"; printf 'Эта сборка уже установлена. Сохраняю подпись без изменений.\n'
else
 REPLACE=1
 if compatible "$APP"; then
  printf 'Обнаружена другая сборка с тем же протоколом. Обновляю хост, прежняя версия останется в резерве.\n'
 fi
 known "$SRC" || fail "В архиве нет системного модуля."
 if [ -z "$LOCAL_ID" ]; then
  STAGE="$(mktemp -d "$HOME/Applications/.homeflow-stage.XXXXXX")"
  NEW="$STAGE/Home Flow.app"
  ditto "$SRC" "$NEW"
 fi
 test "$(plist "$NEW" HomeFlowHostProtocol)" = 24.1
 test -x "$NEW/Contents/MacOS/HomeFlow"
 verify_package_host "$NEW" || fail "Подпись скопированного хоста не подтверждена."
 [ "$PACKAGE_HASH" = "$(digest "$NEW")" ] || fail "Идентичность хоста изменилась при копировании."
 if [ "$HAD_APP" = 1 ]; then
  OLD_SIGN="$(signature_kind "$APP")" || fail "Не удалось определить прежнюю подпись. Обновление остановлено."
  if ! printf '%s\n' "$OLD_SIGN" | grep -Fx 'Signature=adhoc' >/dev/null; then
   # Do not silently downgrade an existing certificate-signed installation
   # or replace it with a different signing identity.
   OLD_REQUIREMENT="$(designated_requirement "$APP")"
   [ -n "$OLD_REQUIREMENT" ] || fail "Не определено требование прежней подписи."
   codesign --verify --deep --strict -R="$OLD_REQUIREMENT" "$NEW" || fail "Новый хост не соответствует прежней подписи. Обновление остановлено."
  fi
 fi
fi
# Preserve the old working permission baseline for consolidated module packages.
# Legacy packages without the marker keep their existing installer contract.
MODULE_PACKAGE=0; PRIOR_AX=unknown; PRIOR_SCREEN=unknown; PRIOR_PROBE=unknown
if grep -Fq '<meta name="homeflow-modules" content="1">' "$HERE/Voice UI.html"; then
 MODULE_PACKAGE=1
 [ "$MODE" != --repair-access ] || fail "Для обновления модулей автоматический сброс разрешений запрещён."
 require_permission_snapshot || fail "В пакете отсутствует проверка разрешений."
 if [ "$HAD_APP" = 1 ]; then
  OLD_HOST_HASH="$(digest "$APP")" || fail "Не подтверждена прежняя подпись."
  read_permission_snapshot || fail "Не подтверждён текущий хост или реальные разрешения. Открой рабочий Home Flow, оставь вкладку открытой и повтори проверку. Старая версия не изменена."
  PRIOR_AX="$SNAP_AX"; PRIOR_SCREEN="$SNAP_SCREEN"; PRIOR_PROBE="$SNAP_PROBE"
  [ "$(digest "$APP")" = "$OLD_HOST_HASH" ] || fail "Прежняя подпись изменилась во время проверки."
  DR_COMPATIBLE=yes
  if [ "$REPLACE" = 1 ]; then
   DR_COMPATIBLE=no
   if signature_compatible "$APP" "$NEW"; then DR_COMPATIBLE=yes; fi
  fi
  permission_transition_allowed "$PRIOR_AX" "$PRIOR_SCREEN" "$PRIOR_PROBE" "$DR_COMPATIBLE" || fail "Кандидат имеет несовместимую подпись при выданных разрешениях. Старая версия не изменена."
 fi
fi
TMP="$(mktemp -d "$UI/.update.XXXXXX")"
install -m 600 "$HERE/Voice UI.html" "$TMP/index.html"
shasum -a 256 "$TMP/index.html" | awk '{print $1}' > "$TMP/index.html.sha256"
chmod 600 "$TMP/index.html.sha256"
UI_BACKUP="$(mktemp -d "$BACKUPS/UI.XXXXXX")"
for name in index.html index.html.sha256; do [ ! -f "$UI/$name" ] || cp -p "$UI/$name" "$UI_BACKUP/"; done
# Migrate only when the permanent key is absent. Never print it.
migrate(){ if [ ! -s "$STATE/gemini.key" ] && [ -s "$1/Contents/Resources/gemini.key" ]; then install -m 600 "$1/Contents/Resources/gemini.key" "$STATE/gemini.key"; fi; }
migrate "$APP"
# Migrate legacy keys only from verified Home Flow bundle identifiers before
# the first startup. Never write into a signed application bundle.
for root in "$HOME/Applications" /Applications "$HOME/Downloads"; do
 for old in "$root"/Home\ Flow*.app "$root"/HomeFlow*.app "$root"/Home-Flow*.app; do
  if known "$old"; then migrate "$old"; fi
 done
done
for root in "$HOME"/Downloads/Home-Flow* "$HOME"/Downloads/Home\ Flow*; do
 [ -d "$root" ] && [ ! -L "$root" ] || continue
 case "$root" in *.app) continue;; esac
 for old in "$root"/Home\ Flow*.app "$root"/HomeFlow*.app "$root"/Home-Flow*.app; do
  if known "$old"; then migrate "$old"; fi
 done
done
LSR="/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister"
stop_host(){
 local pid exe owners
 owners="$(/usr/sbin/lsof -nP -iTCP:8766 -sTCP:LISTEN -t 2>/dev/null || true)"
 for pid in $owners $(pgrep -u "$(id -u)" -x HomeFlow 2>/dev/null || true); do
  exe="$(/bin/ps -p "$pid" -o comm=)" || continue
  [ "$exe" = "$APP/Contents/MacOS/HomeFlow" ] || { echo "Порт или имя процесса заняты другой программой. Закрой её вручную." >&2; return 1; }
 done
 for pid in $(pgrep -u "$(id -u)" -x HomeFlow 2>/dev/null || true); do
  [ "$(/bin/ps -p "$pid" -o comm=)" = "$APP/Contents/MacOS/HomeFlow" ] || return 1
  kill -TERM "$pid" 2>/dev/null || true
 done
 for i in {1..40}; do pgrep -u "$(id -u)" -x HomeFlow >/dev/null || break; sleep .1; done
 if pgrep -u "$(id -u)" -x HomeFlow >/dev/null; then return 1; fi
 return 0
}
restore_ui(){
 local name stage result=0
 rollback_ui_paths_safe || return 1
 stage="$(mktemp -d "$UI/.rollback.XXXXXX")" || return 1
 # Stage all replacement files before changing the current UI. Replace the
 # directory entry, not the existing inode (which could have hard links).
 for name in index.html index.html.sha256; do
  if [ -f "$UI_BACKUP/$name" ]; then
   cp -p "$UI_BACKUP/$name" "$stage/$name" || { result=1; break; }
  fi
 done
 if [ "$result" = 0 ]; then
  rollback_ui_paths_safe || result=1
 fi
 if [ "$result" = 0 ]; then
  for name in index.html index.html.sha256; do
   rollback_ui_paths_safe || { result=1; break; }
   if [ -f "$stage/$name" ]; then
    mv -f "$stage/$name" "$UI/$name" || { result=1; break; }
   else
    rm -f "$UI/$name" || { result=1; break; }
   fi
  done
 fi
 rm -f "$stage/index.html" "$stage/index.html.sha256" || result=1
 rmdir "$stage" || result=1
 return "$result"
}
rollback_ui_paths_safe(){
 local name path
 [ -d "$UI" ] && [ ! -L "$UI" ] && [ -d "$UI_BACKUP" ] && [ ! -L "$UI_BACKUP" ] || return 1
 for name in index.html index.html.sha256; do
  for path in "$UI/$name" "$UI_BACKUP/$name"; do
   [ ! -L "$path" ] && { [ ! -e "$path" ] || [ -f "$path" ]; } || return 1
  done
 done
}
# BEGIN MODULE ROLLBACK VERIFICATION
rollback_permission_snapshot(){
 /bin/bash "$HERE/Permission Snapshot.command" 2>/dev/null
}
verify_rollback_ui(){
 local name
 rollback_ui_paths_safe || return 1
 for name in index.html index.html.sha256; do
  if [ -f "$UI_BACKUP/$name" ]; then
   [ -f "$UI/$name" ] && [ ! -L "$UI/$name" ] && cmp -s "$UI_BACKUP/$name" "$UI/$name" || return 1
  else
   [ ! -e "$UI/$name" ] && [ ! -L "$UI/$name" ] || return 1
  fi
 done
}
verify_rollback_host(){
 [ -n "$OLD_HOST_HASH" ] && [ "$(digest "$APP")" = "$OLD_HOST_HASH" ] || return 1
 read_permission_snapshot || return 1
 permission_preserved "$PRIOR_AX" "$PRIOR_SCREEN" "$PRIOR_PROBE" "$SNAP_AX" "$SNAP_SCREEN" "$SNAP_PROBE" || return 1
 [ "$(digest "$APP")" = "$OLD_HOST_HASH" ]
}
# END MODULE ROLLBACK VERIFICATION
rollback_install(){
 printf 'Установка не подтверждена; восстанавливаю прежнее состояние.\n' >&2
 stop_host || return 1
 if [ "$UI_CHANGED" = 1 ] || [ "$MODULE_PACKAGE" = 1 ]; then
  rollback_ui_paths_safe || return 1
 fi
 # During Finder transfer the user may have finished the atomic move just
 # before an interruption. Only recognize an exact verified candidate.
 if [ "$HOST_PLACED" = 0 ] && [ "$REPLACE" = 1 ] && { [ "$HOST_MOVED" = 1 ] || [ "$HAD_APP" = 0 ]; } && known "$APP" &&
    verify_package_host "$APP" >/dev/null 2>&1 && [ "$(digest "$APP")" = "$PACKAGE_HASH" ]; then
  HOST_PLACED=1
 fi
 if [ "$HOST_PLACED" = 1 ]; then
  # Never move a different bundle that appeared at the destination.
  known "$APP" && verify_package_host "$APP" >/dev/null 2>&1 && [ "$(digest "$APP")" = "$PACKAGE_HASH" ] || return 1
  local failed
  failed="$(mktemp -d "$BACKUPS/Failed.XXXXXX")" || return 1
  mv "$APP" "$failed/Home Flow.bundle-backup" || return 1
 fi
 if [ "$HOST_MOVED" = 1 ]; then
  [ ! -e "$APP" ] && [ ! -L "$APP" ] || return 1
  mv "$APP_BACKUP" "$APP" || return 1
 fi
 if [ "$UI_CHANGED" = 1 ]; then restore_ui || return 1; fi
 if [ "$MODULE_PACKAGE" = 1 ]; then
  verify_rollback_ui || return 1
  if [ "$HAD_APP" = 1 ]; then
   [ -n "$OLD_HOST_HASH" ] && [ "$(digest "$APP")" = "$OLD_HOST_HASH" ] || return 1
  fi
 fi
 ROLLBACK_FILES_RESTORED=1
 if [ "$HAD_APP" = 1 ]; then
  known "$APP" || return 1
  if [ -x "$LSR" ]; then "$LSR" -f "$APP" >/dev/null 2>&1 || true; fi
  open "$APP" || return 1
  if [ "$MODULE_PACKAGE" = 1 ]; then
   local deadline=$((SECONDS+30)) verified=0
   while [ "$SECONDS" -lt "$deadline" ]; do
    if verify_rollback_host; then verified=1; break; fi
    sleep 1
   done
   [ "$verified" = 1 ] || return 1
   printf 'Прежний хост и ранее подтверждённые AX/Screen разрешения проверены.\n' >&2
  fi
 fi
 printf 'Прежние файлы восстановлены; запуск предыдущей версии запрошен, если она была установлена.\n' >&2
}
record_result "IN_PROGRESS: обновление Home Flow ($MODE)"
printf 'Останавливаю прежние процессы Home Flow…\n'
stop_host || fail "Не удалось остановить прежний Home Flow."
ROLLBACK=1
if [ "$REPLACE" = 1 ]; then
 if [ "$HAD_APP" = 1 ]; then
  APP_BACKUP="$BACKUPS/Host-$(date +%Y%m%d-%H%M%S)-$$.bundle-backup"
  # Record recovery locations before moving the original bundle.
  printf 'host_backup=%s\nui_backup=%s\n' "$APP_BACKUP" "$UI_BACKUP" >> "$LOCK/owner.txt"
  mv "$APP" "$APP_BACKUP"
  HOST_MOVED=1
 fi
 if [ -n "$LOCAL_ID" ] || [ "$MODE" = --finder-install ]; then
  # Apple's documented mitigation for AppTranslocation is a user move
  # using Finder. Never strip quarantine or bypass Gatekeeper.
  READY_REASON="Ожидание перемещения через Finder"
  printf '\nВ Finder выбрано новое приложение Home Flow.app.\n'
  printf 'Перемести его в папку %s (⌘C, затем ⌘⇧G, введи путь, ⌥⌘V).\n' "$HOME/Applications"
  printf 'Старая версия уже в резерве. Не закрывай установщик. Если передумал, нажми Ctrl+C.\n'
  open -R "$NEW" || fail "Не удалось показать новую версию в Finder."
  moved=0
  for i in {1..300}; do
   if [ ! -e "$NEW" ] && known "$APP"; then
    if verify_package_host "$APP" && [ "$(digest "$APP")" = "$PACKAGE_HASH" ]; then
     HOST_PLACED=1; moved=1; break
    fi
    READY_REASON="В Finder перемещена не та сборка"; fail "$READY_REASON"
   fi
   sleep 1
  done
  [ "$moved" = 1 ] || fail "Перемещение не подтверждено. Восстанавливаю предыдущую версию."
 else
  mv "$NEW" "$APP" || fail "Не удалось установить хост."
  HOST_PLACED=1
 fi
fi
UI_CHANGED=1
if ! mv -f "$TMP/index.html" "$UI/index.html" || ! mv -f "$TMP/index.html.sha256" "$UI/index.html.sha256"; then
 fail "Не удалось обновить интерфейс."
fi
if [ -x "$LSR" ]; then "$LSR" -f "$APP" >/dev/null 2>&1 || true; fi
codesign --verify --deep --strict "$APP" || fail "Подпись хоста не подтверждена."
if [ -n "$LOCAL_ID" ]; then codesign --verify --strict -R="$LOCAL_REQUIREMENT" "$APP" || fail "Установленная локальная подпись не соответствует сертификату."; fi
if [ "$REPLACE" = 0 ]; then
 [ "$BEFORE" = "$(digest "$APP")" ] || fail "Подпись хоста неожиданно изменилась."
else
 [ "$PACKAGE_HASH" = "$(digest "$APP")" ] || fail "Идентичность установленного хоста отличается от пакета."
fi
# Reset only when explicitly requested. Updating alone must not destroy TCC evidence.
# A repair request must not be silently skipped due to an old marker.
if [ "$MODE" = --repair-access ]; then
 mkdir -p "$STATE/PermissionRepair"
 HASH="$(digest "$APP" | sed 's/^CDHash=//')"
 [[ "$HASH" =~ ^[0-9a-fA-F]+$ ]] || fail "Не удалось определить подпись."
 for service in Accessibility ScreenCapture AppleEvents; do
  marker="$STATE/PermissionRepair/$service-$HASH"
  if /usr/bin/tccutil reset "$service" "$ID"; then touch "$marker"
  else printf 'Не удалось сбросить %s для Home Flow. Остальные программы не затронуты.\n' "$service" >&2; fi
 done
fi
if [ "$MODE" = --finder-install ] || [ "$MODE" = --guided-install ]; then
 printf '\nПроверяю запуск нового хоста. Подтверди штатное окно macOS, если оно появится.\n'
 printf 'Если macOS запрашивает подтверждение открытия, внимательно проверь предупреждение.\n'
 printf 'Если обычный запуск запрещён из-за отсутствия нотарификации, решение об открытии принимается только тобой в настройках macOS. При отказе нажми Ctrl+C.\n'
 printf 'Установщик не запрашивает пароли, не меняет Gatekeeper и не сбрасывает разрешения.\n'
 if ! sign_limit 15 /usr/bin/open "$APP" --args --homeflow-restart; then
  printf 'Первый запуск не подтверждён. Можно повторить запуск установленного Home Flow.app через Finder после проверки системного предупреждения.\n' >&2
 fi
else
 if ! open "$APP" --args --homeflow-restart; then READY_REASON="LaunchServices отклонил запуск"; fail "macOS не приняла запуск."; fi
fi
EXPECTED_HASH="${PACKAGE_HASH#CDHash=}"
# A title match cannot prove that the correct native app is running.
# Use the actual authenticated local endpoint. Never echo the token or HTML.
post(){ printf 'header = "X-Home-Flow: %s"\n' "$TOKEN" | curl -q --config - --noproxy '*' -fsS --max-time 3 -H 'Origin: http://127.0.0.1:8766' -H 'Content-Type: application/json' --data '{}' "http://127.0.0.1:8766/$1" 2>/dev/null; }
# Use an explicit private temporary JSON file with plutil, rather than a
# pipe whose stdin behavior differs between system versions.
field(){
 local f result
 f="$(mktemp "$TMP/ready-json.XXXXXX")" || return 1
 printf '%s' "$1" > "$f"
 result="$(/usr/bin/plutil -extract "$2" raw -o - "$f" 2>/dev/null)" || { rm -f "$f"; return 1; }
 rm -f "$f"
 printf '%s' "$result"
}
READY_REASON=initial
reject(){ READY_REASON="$1"; return 1; }
expect(){
 local value
 value="$(field "$1" "$2")" || { reject "JSON: $2 недоступно"; return 1; }
 [ "$value" = "$3" ] || { reject "JSON: $2 не совпадает (значение: $value)"; return 1; }
}
ready(){
 local TOKEN identity code pid actualpath
 TOKEN="$(curl -q --noproxy '*' -fsS --max-time 1 http://127.0.0.1:8766/ 2>/dev/null | sed -nE 's/^const LOCAL_TOKEN="([[:xdigit:]]{64})";$/\1/p' | head -n 1)" || { reject "HTTP: интерфейс не отвечает"; return 1; }
 [[ "$TOKEN" =~ ^[[:xdigit:]]{64}$ ]] || { reject "HTTP: сессия не распознана"; return 1; }
 identity="$(post lab_identity)" || { reject "HTTP: lab_identity не отвечает"; return 1; }
 expect "$identity" host_protocol 24.1 || return 1
 expect "$identity" appkit_ready true || return 1
 expect "$identity" bundle_id "$ID" || return 1
 expect "$identity" running_bundle_id "$ID" || return 1
 actualpath="$(field "$identity" bundle_path)" || { reject "JSON: путь недоступен"; return 1; }
 case "$actualpath" in
  */AppTranslocation/*) reject "Gatekeeper запустил приложение из AppTranslocation, а не из постоянной папки. Нужна проверка доверия к пакету в Finder/macOS."; return 1;;
 esac
 [ "$actualpath" = "$APP" ] || { reject "Путь приложения: $actualpath"; return 1; }
 pid="$(field "$identity" pid)" || { reject "JSON: PID недоступен"; return 1; }
 [[ "$pid" =~ ^[0-9]+$ ]] || { reject "PID не распознан"; return 1; }
 # Do not combine grep -q with pipefail: early pipe closure can turn a valid
 # listener into an error. Read the bounded lsof response before matching.
 local listeners
 listeners="$(/usr/sbin/lsof -nP -a -p "$pid" -iTCP:8766 -sTCP:LISTEN -t 2>/dev/null)" || { reject "lsof: процесс $pid не подтверждён как владелец порта"; return 1; }
 printf '%s\n' "$listeners" | grep -Fx "$pid" >/dev/null || { reject "lsof: PID не совпадает"; return 1; }
 code="$(post lab_code_identity)" || { reject "HTTP: lab_code_identity не отвечает"; return 1; }
 expect "$code" dynamic_validity 0 || return 1
 expect "$code" disk_validity 0 || return 1
 expect "$code" static_identity_matches_disk true || return 1
 expect "$code" self_static.cdhash "$EXPECTED_HASH" || return 1
 if [ "$MODULE_PACKAGE" = 1 ]; then
  local capabilities expected_ui expected_build
  expected_build="$(plist "$APP" HomeFlowBuildID)" || { reject "Метка сборки отсутствует"; return 1; }
  [ -n "$expected_build" ] || { reject "Метка сборки пуста"; return 1; }
  expect "$identity" build_id "$expected_build" || return 1
  capabilities="$(post module_capabilities)" || { reject "Контракт модулей недоступен"; return 1; }
  expect "$capabilities" modules_api 1 || return 1
  expected_ui="$(shasum -a 256 "$HERE/Voice UI.html" | awk '{print $1}')"
  expect "$capabilities" ui_sha256 "$expected_ui" || return 1
  if [ "$PRIOR_AX" = granted ]; then expect "$capabilities" permissions.accessibility granted || return 1; fi
  if [ "$PRIOR_SCREEN" = granted ]; then expect "$capabilities" permissions.screen_capture granted || return 1; fi
  if [ "$HAD_APP" = 1 ]; then
   read_permission_snapshot || { reject "Живой снимок разрешений нового хоста не подтверждён"; return 1; }
   permission_preserved "$PRIOR_AX" "$PRIOR_SCREEN" "$PRIOR_PROBE" "$SNAP_AX" "$SNAP_SCREEN" "$SNAP_PROBE" || { reject "Прежние разрешения или AX IPC не подтверждены"; return 1; }
  fi
 fi
 READY_REASON=ok
}
STARTED=0
if [ "$MODE" = --finder-install ] || [ "$MODE" = --guided-install ]; then
 # Interactive confirmation may take longer than the ordinary CI startup.
 # No automatic retries or security changes. Wait only for exact native identity.
 DEADLINE=$((SECONDS+120))
 while [ "$SECONDS" -lt "$DEADLINE" ]; do
  if ready; then STARTED=1; break; fi
  case "$READY_REASON" in *AppTranslocation*) break;; esac
  sleep 1
 done
else
 for i in {1..30}; do if ready; then STARTED=1; break; fi; sleep .3; done
fi
if [ "$STARTED" = 0 ]; then
 printf 'Последняя проверка: %s\n' "$READY_REASON" >&2
 fail "Не подтверждены PID, подпись, путь или готовность нового хоста. Журнал: $STATE/startup.log."
fi
# Do not move other copies or replace the launcher until the new host is verified.
ROLLBACK=0
ARCHIVE="$(mktemp -d "$BACKUPS/Old-versions.XXXXXX")"
COUNT=0; SKIPPED=0
archive_old(){
 local old="$1" target
 [ "$old" != "$APP" ] || return 0
 known "$old" || return 0
 target="$ARCHIVE/$(basename "$old" .app)-$COUNT.bundle-backup"
 if [ -x "$LSR" ]; then "$LSR" -u "$old" >/dev/null 2>&1 || true; fi
 if mv "$old" "$target" 2>/dev/null; then COUNT=$((COUNT+1)); printf 'Старая копия сохранена: %s\n' "$old"
 else SKIPPED=$((SKIPPED+1)); printf 'Не удалось перенести (оставлена): %s\n' "$old" >&2
  if [ -x "$LSR" ]; then "$LSR" -f "$old" >/dev/null 2>&1 || true; fi
 fi
}
# Scan only known Home Flow names in Applications and previous release folders.
# Guided installs never move anything from Downloads.
if [ "$MODE" = --guided-install ]; then
 archive_old "/Applications/Home Flow.app"
else
# A matching CFBundleIdentifier is mandatory; no unrelated files or downloads are deleted.
for root in "$HOME/Applications" /Applications "$HOME/Downloads"; do
 for old in "$root"/Home\ Flow*.app "$root"/HomeFlow*.app "$root"/Home-Flow*.app; do archive_old "$old"; done
done
for root in "$HOME"/Downloads/Home-Flow* "$HOME"/Downloads/Home\ Flow*; do
 [ -d "$root" ] && [ ! -L "$root" ] || continue
 case "$root" in *.app) continue;; esac
 for old in "$root"/Home\ Flow*.app "$root"/HomeFlow*.app "$root"/Home-Flow*.app; do archive_old "$old"; done
done
fi
printf 'Старые копии перенесены в резерв: %s. Не удалось перенести: %s.\n' "$COUNT" "$SKIPPED"
if [ "$LAUNCHER_OK" = 1 ]; then
 if mkdir -p "$HOME/Desktop" && install -m 755 "$HERE/Открыть Home Flow.command" "$LAUNCHER" && [ -x "$LAUNCHER" ]; then
  : # Keep the original Gatekeeper policy.
 else LAUNCHER_OK=0; printf 'Ярлык на рабочем столе создать не удалось.\n' >&2; fi
fi
printf '\nHome Flow V24 audit: подтверждены запуск, подпись и идентичность процесса.\n'
if [ "$LAUNCHER_OK" = 1 ]; then printf 'Ярлык: %s\n' "$LAUNCHER"; fi
printf 'Приложение: %s\n' "$APP"
printf 'Разрешения и управление другими приложениями требуют отдельной проверки.\n'
if [ "$MODE" = --guided-install ] && [ -f "$HERE/Диагностика Home Flow.command" ] && [ ! -L "$STATE/Диагностика Home Flow.command" ]; then
 if ! install -m 700 "$HERE/Диагностика Home Flow.command" "$STATE/Диагностика Home Flow.command"; then
  printf 'Не удалось сохранить ярлык диагностики; используй файл из пакета.\n' >&2
 fi
fi
record_result "SUCCESS: V24, CDHash=$EXPECTED_HASH, mode=$MODE"
# Show the browser only after the installed native identity is verified.
# Reopen is an AppKit event, not an additional process.
open "$APP" || printf 'Home Flow установлен; не удалось открыть интерфейс. Используй ярлык на рабочем столе.\n' >&2
