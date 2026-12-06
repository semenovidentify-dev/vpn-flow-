#!/bin/bash
# Permanent local Home Flow signature. No SIP/TCC reset or system-wide trust.
set -euo pipefail
umask 077
PATH=/usr/bin:/bin:/usr/sbin:/sbin
export PATH
STATE="$HOME/Library/Application Support/Home Flow"
SIGN="$STATE/Signing"
KC="$HOME/Library/Keychains/login.keychain-db"
CERT="$SIGN/certificate.der"
PIN="$SIGN/identity.sha1"
ID='media.semenov.homeflow'
NAME='Home Flow Local Code Signing'
DEST="$HOME/Applications/Home Flow.app"
TMP=''; STAGE=''
cleanup(){ [ -z "$TMP" ] || rm -rf "$TMP"; [ -z "$STAGE" ] || rm -rf "$STAGE"; }
trap cleanup EXIT
fail(){ printf '\nОшибка: %s\n' "$*" >&2; exit 1; }
[ "$(uname -s)" = Darwin ] || fail 'Требуется macOS.'
[ -f "$KC" ] || fail 'Не найдена личная связка ключей login.'
mkdir -p "$SIGN"
chmod 700 "$SIGN"
fingerprint(){ /usr/bin/openssl x509 -inform DER -in "$1" -noout -fingerprint -sha1 | /usr/bin/sed 's/.*=//;s/://g' | /usr/bin/tr '[:lower:]' '[:upper:]'; }
valid_hash(){ [[ "$1" =~ ^[0-9A-F]{40}$ ]]; }
has_identity(){ /usr/bin/security find-identity -p codesigning "$KC" | /usr/bin/grep -F "$1" >/dev/null; }
valid_identity(){ /usr/bin/security find-identity -v -p codesigning "$KC" | /usr/bin/grep -F "$1" >/dev/null; }
ensure_identity(){
 if [ -f "$PIN" ] || [ -f "$CERT" ]; then
  [ -s "$PIN" ] && [ -s "$CERT" ] || fail 'Неполное состояние подписи. Не создаю новый сертификат автоматически.'
  HASH="$(cat "$PIN")"; valid_hash "$HASH" || fail 'Некорректный отпечаток.'
  [ "$(fingerprint "$CERT")" = "$HASH" ] || fail 'Сертификат не соответствует сохранённому отпечатку.'
  has_identity "$HASH" || fail 'Сохранённый сертификат или его закрытый ключ отсутствует в login. Восстанови его, не создавай новый.'
 else
  printf '%s\n' 'Однократно создаётся локальный сертификат Home Flow. Доверие ограничено подписью кода в твоём профиле; системная защита не отключается.'
  printf '%s' 'Создать сертификат? [y/N] '; read -r answer
  [[ "$answer" = y || "$answer" = Y ]] || fail 'Отменено.'
  TMP="$(mktemp -d "${TMPDIR:-/tmp}/homeflow-sign.XXXXXX")"
  cat > "$TMP/openssl.cnf" <<'CNF'
[req]
prompt = no
distinguished_name = dn
x509_extensions = signing
[dn]
CN = Home Flow Local Code Signing
[signing]
basicConstraints = critical,CA:FALSE
keyUsage = critical,digitalSignature
extendedKeyUsage = critical,codeSigning
subjectKeyIdentifier = hash
CNF
  /usr/bin/openssl req -new -x509 -newkey rsa:2048 -nodes -sha256 -days 3650 -config "$TMP/openssl.cnf" -keyout "$TMP/key.pem" -out "$TMP/cert.pem" 2>/dev/null
  /usr/bin/openssl x509 -in "$TMP/cert.pem" -outform DER -out "$TMP/cert.der"
  HASH="$(fingerprint "$TMP/cert.der")"; valid_hash "$HASH" || fail 'Не удалось получить отпечаток.'
  /usr/bin/openssl rand -hex 32 > "$TMP/password"
  /usr/bin/openssl pkcs12 -export -inkey "$TMP/key.pem" -in "$TMP/cert.pem" -name "$NAME" -keypbe PBE-SHA1-3DES -certpbe PBE-SHA1-3DES -macalg sha1 -passout "file:$TMP/password" -out "$TMP/identity.p12"
  /usr/bin/security import "$TMP/identity.p12" -k "$KC" -f pkcs12 -P "$(cat "$TMP/password")" -T /usr/bin/codesign
  install -m 600 "$TMP/cert.der" "$CERT"
  printf '%s\n' "$HASH" > "$PIN"
  rm -rf "$TMP"; TMP=''
  has_identity "$HASH" || fail 'Связка ключей не подтвердила импорт. Не создавай второй сертификат.'
 fi
 if ! valid_identity "$HASH"; then
  printf '%s\n' 'macOS может запросить пароль/подтверждение доверия к локальному сертификату только для подписи кода.'
  /usr/bin/security add-trusted-cert -r trustRoot -p codeSign -k "$KC" "$CERT" || fail 'Не удалось настроить доверие. В Связке ключей разреши подпись кода только для Home Flow Local Code Signing, затем повтори.'
 fi
 valid_identity "$HASH" || fail 'macOS не признала сертификат пригодным для подписи. Не заменяю установленное приложение.'
}
check_app(){
 [ -d "$1" ] && [ ! -L "$1" ] && [ -x "$1/Contents/MacOS/HomeFlow" ] || fail 'Приложение Home Flow не найдено.'
 [ "$(/usr/libexec/PlistBuddy -c 'Print CFBundleIdentifier' "$1/Contents/Info.plist")" = "$ID" ] || fail 'Неверный идентификатор приложения.'
}
sign_app(){
 local app="$1" req
 check_app "$app"
 ensure_identity
 req="identifier \"$ID\" and certificate leaf = H\"$HASH\""
 /usr/bin/codesign --force --sign "$HASH" --keychain "$KC" --timestamp=none -r="designated => $req" "$app"
 /usr/bin/codesign --verify --strict --deep -R="$req" "$app"
 printf '\nПодпись проверена. Отпечаток: %s\n' "$HASH"
 /usr/bin/codesign -d -r- "$app" 2>&1
}
case "${1:-}" in
 --sign-app) [ "$#" -eq 2 ] || fail 'Нужен путь к подготовленному приложению.'; sign_app "$2"; exit 0;;
 '') :;;
 *) fail 'Неизвестный параметр.';;
esac
check_app "$DEST"
STAGE="$(mktemp -d "$HOME/Applications/.homeflow-sign.XXXXXX")"
APP="$STAGE/Home Flow.app"
/usr/bin/ditto "$DEST" "$APP"
sign_app "$APP"
/usr/bin/pkill -x HomeFlow 2>/dev/null || true
for i in {1..30}; do /usr/bin/pgrep -x HomeFlow >/dev/null || break; sleep .1; done
if /usr/bin/pgrep -x HomeFlow >/dev/null; then fail 'Home Flow ещё работает. Закрой приложение и повтори.'; fi
mkdir -p "$STATE/Backups"
BACKUP="$STATE/Backups/Home Flow before local signing $(date +%Y%m%d-%H%M%S)-$$.bundle-backup"
mv "$DEST" "$BACKUP"
if ! mv "$APP" "$DEST"; then mv "$BACKUP" "$DEST"; fail 'Замена не удалась, предыдущая версия восстановлена.'; fi
/usr/bin/codesign --verify --strict --deep "$DEST"
/usr/bin/touch "$DEST"
/usr/bin/open "$DEST"
printf '\nГотово: Home Flow подписан постоянным локальным сертификатом.\nСтарая подпись сохранена в резервной копии. Ключ Gemini и настройки не изменены.\nОдин раз подтверди Accessibility и запись экрана для новой подписи.\n'
