#!/bin/bash
# Install or adopt the exact previously tested CI23 host. No keychain,
# signing, TCC reset, sudo, or manual filesystem transfer.
set -euo pipefail
umask 077
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
HERE="$(cd "$(dirname "$0")" && pwd)"
STATE="$HOME/Library/Application Support/Home Flow"
UI="$STATE/UI"
BACKUPS="$STATE/Backups"
LOCK="$STATE/install.lock"
STATUS="$STATE/last-install-status.txt"
USER_APP="$HOME/Applications/Home Flow.app"
SYSTEM_APP="/Applications/Home Flow.app"
EXPECTED=a5fd4762439af0398fc11790de1ae48d352ea980
ID=media.semenov.homeflow
LSR="/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister"
TARGET=""; OLD=""; REC=""; STAGE=""; HELD=0; CHANGED=0; UI_CHANGED=0; SUCCESS=0; INSTALL_NEW=0
SRC="$HERE/Home Flow.host-bundle"
FAIL_REASON=""
READY_REASON=""
# macOS ships Bash 3.2, which has no BASHPID variable.
INSTALLER_PID="$$"
[[ "$INSTALLER_PID" =~ ^[0-9]+$ ]] || exit 1
fail(){ FAIL_REASON="$*"; printf '\nHome Flow: %s\n' "$*" >&2; exit 1; }
reject(){ READY_REASON="$1"; return 1; }
[ "$(uname -s)" = Darwin ] && [ "$(uname -m)" = arm64 ] || fail "Требуется Mac с Apple Silicon."
[ ! -L "$STATE" ] && [ ! -L "$UI" ] && [ ! -L "$BACKUPS" ] && [ ! -L "$LOCK" ] && [ ! -L "$STATUS" ] || fail "Небезопасный путь. Ничего не изменено."
[ ! -L "$HOME/Applications" ] || fail "Небезопасный путь домашней папки Программы."
(cd "$HERE" && shasum -a 256 -c Package.sha256 >/dev/null) || fail "Пакет повреждён."
plist(){ /usr/libexec/PlistBuddy -c "Print $2" "$1/Contents/Info.plist" 2>/dev/null; }
known(){ [ -d "$1" ] && [ ! -L "$1" ] && [ "$(plist "$1" CFBundleIdentifier || true)" = "$ID" ] && codesign --verify --strict --deep -R="identifier \"$ID\"" "$1" 2>/dev/null; }
hash(){ codesign -dv --verbose=4 "$1" 2>&1 | sed -n 's/^CDHash=//p'; }
exact(){ known "$1" && [ "$(hash "$1")" = "$EXPECTED" ] && [ "$(plist "$1" HomeFlowHostProtocol || true)" = 24.1 ]; }
for app in "$USER_APP" "$SYSTEM_APP"; do
 if [ -e "$app" ] || [ -L "$app" ]; then known "$app" || fail "Неподтверждённое приложение: $app. Ничего не изменено."; fi
done
# Prefer the system copy whose actual launch is documented on the owner's Mac.
if exact "$SYSTEM_APP"; then TARGET="$SYSTEM_APP"; OLD="$USER_APP"
elif exact "$USER_APP"; then TARGET="$USER_APP"; OLD="$SYSTEM_APP"
else
 exact "$SRC" || fail "Проверенная V24 отсутствует в пакете. Ничего не изменено."
 INSTALL_NEW=1
 # Use the system Applications folder if writable and free, matching the
 # owner's earlier successful native launch. Otherwise use ~/Applications.
 if [ ! -e "$SYSTEM_APP" ] && [ -w /Applications ]; then
  TARGET="$SYSTEM_APP"; OLD="$USER_APP"
 elif [ ! -e "$USER_APP" ]; then
  TARGET="$USER_APP"; OLD="$SYSTEM_APP"
 elif [ ! -e "$SYSTEM_APP" ]; then
  TARGET="$USER_APP"; OLD="$USER_APP"
 else
  fail "Две разные старые копии. Автоматическая замена не подтверждена; данные сохранены."
 fi
fi
if [ -d "$OLD" ]; then
 [ -w "$(dirname "$OLD")" ] || fail "Нет доступа для сохранения старой копии. Ничего не изменено."
 if ! codesign -dv --verbose=4 "$OLD" 2>&1 | grep -Fx 'Signature=adhoc' >/dev/null; then fail "Другая копия имеет отдельный сертификат. Автоматически не заменяю."; fi
else OLD=""; fi
mkdir -p "$STATE" "$UI" "$BACKUPS" "$HOME/Applications"
# Do not reclaim an unknown transaction. A dead CI23 lock can be retained as
# evidence only when the original verified V23 is already restored at its path.
if [ -d "$LOCK" ]; then
 [ -f "$LOCK/owner.txt" ] && [ ! -L "$LOCK/owner.txt" ] || fail "Не подтверждён журнал предыдущей установки."
 owner="$(sed -n 's/^pid=//p' "$LOCK/owner.txt")"
 [[ "$owner" =~ ^[0-9]+$ ]] || fail "Не подтверждён PID прежнего установщика."
 if kill -0 "$owner" 2>/dev/null; then fail "Предыдущий установщик ещё работает. Ничего не изменено."; fi
 grep -Fx 'build=CI-23-1a8076ba83b5' "$LOCK/owner.txt" >/dev/null || fail "Журнал другой установки. Ничего не изменено."
 known "$USER_APP" && [ "$(hash "$USER_APP")" = 26fdf694cafb35b7560c3234477b58fc6b887c20 ] || fail "Предыдущий хост не подтверждён. Резерв сохранён."
 stale="$(mktemp -d "$BACKUPS/Interrupted-lock.XXXXXX")"
 mv "$LOCK" "$stale/install.lock" || fail "Не удалось сохранить прежний журнал."
fi
mkdir "$LOCK" 2>/dev/null || fail "Другая установка уже выполняется."
HELD=1
record(){ local t; t="$(mktemp "$STATE/.result.XXXXXX")"; printf '%s\nbuild=CI23-recovery\n' "$1" > "$t"; chmod 600 "$t"; mv -f "$t" "$STATUS"; }
stop(){ pkill -u "$(id -u)" -x HomeFlow 2>/dev/null || true; for i in {1..50}; do pgrep -u "$(id -u)" -x HomeFlow >/dev/null || return 0; sleep .1; done; return 1; }
launch(){ if [ -x "$LSR" ]; then "$LSR" -f "$1" >/dev/null 2>&1 || true; fi; /usr/bin/open -n "$1" --args --homeflow-restart; }
finish(){
 local rc=$? good=1
 trap - EXIT INT TERM HUP
 if [ "$CHANGED" = 1 ] && [ "$SUCCESS" != 1 ]; then
  printf '\nВозвращаю предыдущее состояние.\n' >&2
  stop || good=0
  if [ "$good" = 1 ]; then
   if [ "$INSTALL_NEW" = 1 ] && exact "$TARGET"; then
    mv "$TARGET" "$REC/Failed-candidate.bundle-backup" || good=0
   fi
   if [ -n "$OLD" ] && [ -d "$REC/Previous.bundle-backup" ]; then
    [ ! -e "$OLD" ] && [ ! -L "$OLD" ] && mv "$REC/Previous.bundle-backup" "$OLD" || good=0
   fi
   if [ "$UI_CHANGED" = 1 ]; then
    for name in index.html index.html.sha256; do
     if [ -f "$REC/$name" ]; then cp -p "$REC/$name" "$UI/$name" || good=0
     else rm -f "$UI/$name" || good=0; fi
    done
   fi
   if [ -n "$OLD" ] && known "$OLD"; then launch "$OLD" || good=0; elif [ "$INSTALL_NEW" = 0 ] && exact "$TARGET"; then launch "$TARGET" || good=0; fi
  fi
  if [ "$good" != 1 ]; then record "FAILED: восстановление не подтверждено; причина: ${FAIL_REASON:-${READY_REASON:-не определена}}; резерв: $REC" || true; exit "$rc"; fi
  record "FAILED: запуск V24 не подтверждён; причина: ${FAIL_REASON:-${READY_REASON:-не определена}}; прежние файлы восстановлены" || true
 elif [ "$SUCCESS" != 1 ]; then
  record "FAILED: ${FAIL_REASON:-установка остановлена до изменения приложения}" || true
 fi
 if [ -n "$STAGE" ]; then rm -rf "$STAGE"; fi
 if [ "$HELD" = 1 ]; then rm -f "$LOCK/owner.txt"; rmdir "$LOCK" || true; fi
 exit "$rc"
}
trap finish EXIT
trap 'FAIL_REASON="Установка прервана пользователем"; exit 130' INT
trap 'FAIL_REASON="Установка прервана"; exit 143' TERM
trap 'FAIL_REASON="Окно Терминала закрыто"; exit 129' HUP
# Restrict only the app's own directories after taking the installation lock.
chmod 700 "$STATE" "$UI" "$BACKUPS" || fail "Не удалось установить приватные права папок Home Flow."
REC="$(mktemp -d "$BACKUPS/Recovery.XXXXXX")"
if [ "$INSTALL_NEW" = 1 ]; then
 STAGE="$(mktemp -d "$(dirname "$TARGET")/.homeflow-install.XXXXXX")"
 ditto "$SRC" "$STAGE/Home Flow.app"
 exact "$STAGE/Home Flow.app" || fail "Копия не соответствует проверенной подписи."
fi
printf 'pid=%s\nbuild=CI23-recovery\nhost_backup=%s\nui_backup=%s\n' "$INSTALLER_PID" "$REC/Previous.bundle-backup" "$REC" > "$LOCK/owner.txt"
chmod 600 "$LOCK/owner.txt"
for name in index.html index.html.sha256; do
 [ ! -L "$UI/$name" ] || fail "Небезопасный путь интерфейса."
 [ ! -f "$UI/$name" ] || cp -p "$UI/$name" "$REC/$name"
done
install -m 600 "$HERE/Voice UI.html" "$REC/new.html"
# Install a one-click diagnostic in Application Support and expose it on Desktop.
DIAG_SOURCE="$HERE/Диагностика Home Flow.command"
DIAG_TARGET="$STATE/Диагностика Home Flow.command"
if [ -f "$DIAG_SOURCE" ] && [ ! -L "$DIAG_SOURCE" ] && [ ! -L "$DIAG_TARGET" ]; then
 install -m 700 "$DIAG_SOURCE" "$DIAG_TARGET"
 mkdir -p "$HOME/Desktop"
 DIAG_LAUNCHER="$HOME/Desktop/Диагностика Home Flow.command"
 if [ ! -L "$DIAG_LAUNCHER" ] && { [ ! -e "$DIAG_LAUNCHER" ] || grep -Fq 'HOME FLOW MANAGED DIAGNOSTIC v1' "$DIAG_LAUNCHER"; }; then
  DIAG_TMP="$(mktemp "$HOME/Desktop/.homeflow-diagnostic.XXXXXX")"
  printf '#!/bin/bash\n# HOME FLOW MANAGED DIAGNOSTIC v1\nexec /bin/bash %q\n' "$DIAG_TARGET" > "$DIAG_TMP"
  chmod 755 "$DIAG_TMP"
  mv -f "$DIAG_TMP" "$DIAG_LAUNCHER"
 fi
fi
shasum -a 256 "$REC/new.html" | awk '{print $1}' > "$REC/new.sha256"
chmod 600 "$REC/new.sha256"
# Keep the persistent API key. Migrate a legacy bundle key only when absent.
if [ ! -s "$STATE/gemini.key" ] && [ -n "$OLD" ] && [ -f "$OLD/Contents/Resources/gemini.key" ] && [ ! -L "$OLD/Contents/Resources/gemini.key" ] && [ ! -e "$STATE/gemini.key" ] && [ ! -L "$STATE/gemini.key" ]; then
 install -m 600 "$OLD/Contents/Resources/gemini.key" "$STATE/gemini.key"
fi
record "IN_PROGRESS: установка проверенной V24"
printf 'Проверенная V24: %s\n' "$TARGET"
CHANGED=1
stop || fail "Не удалось остановить прежний Home Flow."
if [ -n "$OLD" ]; then
 if [ -x "$LSR" ]; then "$LSR" -u "$OLD" >/dev/null 2>&1 || true; fi
 mv "$OLD" "$REC/Previous.bundle-backup" || fail "Не удалось сохранить старое приложение."
fi
if [ "$INSTALL_NEW" = 1 ]; then
 [ ! -e "$TARGET" ] && [ ! -L "$TARGET" ] || fail "Путь назначения занят."
 mv "$STAGE/Home Flow.app" "$TARGET" || fail "Не удалось установить приложение."
fi
UI_CHANGED=1
mv -f "$REC/new.html" "$UI/index.html"
mv -f "$REC/new.sha256" "$UI/index.html.sha256"
exact "$TARGET" || fail "Подпись V24 изменилась."
if [ -x "$LSR" ]; then "$LSR" -f "$TARGET" >/dev/null 2>&1 || true; fi
printf 'Запускаю V24. Подтверди системное окно, если macOS его покажет. Пароль связки не требуется.\n'
if ! /usr/bin/perl -e 'alarm shift; exec @ARGV or die "exec failed: $!"' 15 /usr/bin/open -n "$TARGET" --args --homeflow-restart; then
 printf 'macOS не подтвердила первый запуск. Ожидаю разрешённого пользователем открытия приложения.\n' >&2
fi
field(){ local f; f="$(mktemp "$REC/.json.XXXXXX")"; printf '%s' "$1" > "$f"; /usr/bin/plutil -extract "$2" raw -o - "$f" 2>/dev/null; local rc=$?; rm -f "$f"; return "$rc"; }
post(){ printf 'header = "X-Home-Flow: %s"\n' "$TOKEN" | curl --config - --noproxy '*' -fsS --max-time 3 -H 'Origin: http://127.0.0.1:8766' -H 'Content-Type: application/json' --data '{}' "http://127.0.0.1:8766/$1" 2>/dev/null; }
expect(){ local value; value="$(field "$1" "$2")" || { reject "Ответ не содержит поле $2"; return 1; }; [ "$value" = "$3" ] || { reject "$2: ожидалось $3, получено $value"; return 1; }; }
ready(){
 local TOKEN identity code pid actualpath listeners
 TOKEN="$(curl --noproxy '*' -fsS --max-time 1 http://127.0.0.1:8766/ 2>/dev/null | sed -nE 's/^const LOCAL_TOKEN="([[:xdigit:]]{64})";$/\1/p' | head -n 1)" || {
  listeners="$(/usr/sbin/lsof -nP -iTCP:8766 -sTCP:LISTEN 2>/dev/null | tr '\n' ';' || true)"
  reject "HTTP 8766 не отвечает; слушатели: ${listeners:-нет}"; return 1;
 }
 [[ "$TOKEN" =~ ^[[:xdigit:]]{64}$ ]] || { reject "На 8766 ответил не интерфейс Home Flow"; return 1; }
 identity="$(post lab_identity)" || { reject "Не отвечает /lab_identity на 8766"; return 1; }
 expect "$identity" host_protocol 24.1 || return 1
 expect "$identity" appkit_ready true || { [ "$(field "$identity" appkit_ready || true)" = false ] && reject "AppKit ещё не завершил запуск"; return 1; }
 expect "$identity" bundle_id "$ID" || return 1
 expect "$identity" running_bundle_id "$ID" || return 1
 actualpath="$(field "$identity" bundle_path)" || { reject "Не удалось получить путь запущенного приложения"; return 1; }
 case "$actualpath" in */AppTranslocation/*) reject "Gatekeeper запустил приложение из AppTranslocation: $actualpath"; return 1;; esac
 [ "$actualpath" = "$TARGET" ] || { reject "Запущена другая копия: $actualpath (ожидалась $TARGET)"; return 1; }
 pid="$(field "$identity" pid)" || { reject "Не удалось получить PID Home Flow"; return 1; }
 [[ "$pid" =~ ^[0-9]+$ ]] || { reject "PID Home Flow некорректен"; return 1; }
 listeners="$(/usr/sbin/lsof -nP -a -p "$pid" -iTCP:8766 -sTCP:LISTEN -t 2>/dev/null)" || { reject "PID $pid не владеет слушателем 8766"; return 1; }
 printf '%s\n' "$listeners" | grep -Fx "$pid" >/dev/null || { reject "Слушатель 8766 принадлежит другому PID: $listeners"; return 1; }
 code="$(post lab_code_identity)" || { reject "Не отвечает /lab_code_identity"; return 1; }
 expect "$code" dynamic_validity 0 || return 1
 expect "$code" disk_validity 0 || return 1
 expect "$code" static_identity_matches_disk true || return 1
 expect "$code" self_static.cdhash "$EXPECTED" || return 1
 READY_REASON=ok
}
deadline=$((SECONDS+120))
while [ "$SECONDS" -lt "$deadline" ]; do
 if ready; then SUCCESS=1; break; fi
 sleep 1
done
if [ "$SUCCESS" != 1 ]; then
 printf 'Последняя проверка: %s\n' "$READY_REASON" >&2
 fail "Запуск проверенной V24 не подтверждён. Причина: $READY_REASON"
fi
# Only after native readiness: update the managed shortcut, retain backups.
record "SUCCESS: V24 CI23, CDHash=$EXPECTED, path=$TARGET"
launcher="$HOME/Desktop/Открыть Home Flow.command"
if [ ! -L "$launcher" ] && { [ ! -e "$launcher" ] || grep -Fq 'HOME FLOW MANAGED LAUNCHER v1' "$launcher"; }; then
 if mkdir -p "$HOME/Desktop"; then
  tmp="$(mktemp "$HOME/Desktop/.homeflow-launcher.XXXXXX")"
  printf '#!/bin/bash\n# HOME FLOW MANAGED LAUNCHER v1\nexec /usr/bin/open %q\n' "$TARGET" > "$tmp"
  chmod 755 "$tmp"
  mv -f "$tmp" "$launcher"
 fi
fi
printf '\nV24 запущена: %s. Старое приложение (если было) сохранено в резерве. Подпись не менялась.\n' "$TARGET"
printf 'В Соне открой Настройки → Разрешения macOS. Нужные разрешения предоставляются только тобой.\n'
/usr/bin/open "$TARGET" || true
