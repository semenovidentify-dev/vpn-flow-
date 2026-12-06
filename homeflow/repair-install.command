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
[[ "$MODE" = --repair-access || "$MODE" = --install || "$MODE" = --check ]] || { echo "Неизвестный режим."; exit 1; }
fail(){ printf '\nHome Flow: %s\n' "$*" >&2; exit 1; }
[ "$(uname -s)" = Darwin ] || fail "Требуется macOS."
[ "$(uname -m)" = arm64 ] || fail "Требуется Mac с Apple Silicon."
plist(){ /usr/libexec/PlistBuddy -c "Print $2" "$1/Contents/Info.plist" 2>/dev/null; }
known(){ [ -d "$1" ] && [ ! -L "$1" ] && [ "$(plist "$1" CFBundleIdentifier || true)" = "$ID" ]; }
compatible(){ known "$1" && [ "$(plist "$1" HomeFlowHostProtocol || true)" = 22.3 ] && [ -x "$1/Contents/MacOS/HomeFlow" ] && codesign --verify --deep --strict "$1" 2>/dev/null; }
digest(){ codesign -dv --verbose=4 "$1" 2>&1 | grep '^CDHash='; }
(cd "$HERE" && shasum -a 256 -c "Package.sha256") || fail "Архив повреждён."
grep -Fq '<meta name="homeflow-host" content="22.3">' "$HERE/Voice UI.html" || fail "Интерфейс несовместим."
grep -Fq '<title>Home Flow V22.3 candidate</title>' "$HERE/Voice UI.html" || fail "Неверная версия интерфейса."
if [ "$MODE" = --check ]; then
 known "$SRC" || fail "В архиве отсутствует корректный хост."
 test "$(plist "$SRC" HomeFlowHostProtocol)" = 22.3
 file "$SRC/Contents/MacOS/HomeFlow" | grep -E 'Mach-O.*arm64'
 bash -n "$HERE/Открыть Home Flow.command"
 printf 'Проверка пакета успешна. Ничего не установлено.\n'; exit
fi
[ ! -L "$STATE" ] && [ ! -L "$UI" ] && [ ! -L "$APP" ] || fail "Обнаружена символическая ссылка в пути установки."
mkdir -p "$UI" "$HOME/Applications" "$BACKUPS" "$HOME/Desktop"
chmod 700 "$UI"
STAGE=""; TMP=""; UI_BACKUP=""; APP_BACKUP=""
cleanup(){ [ -z "$STAGE" ] || rm -rf "$STAGE"; [ -z "$TMP" ] || rm -rf "$TMP"; }
trap cleanup EXIT
[ ! -L "$LAUNCHER" ] || fail "Ярлык является символической ссылкой. Не изменяю его."
if [ -e "$LAUNCHER" ] && ! grep -Fq 'HOME FLOW MANAGED LAUNCHER v1' "$LAUNCHER" 2>/dev/null; then fail "На рабочем столе уже существует другой файл «Открыть Home Flow.command». Не перезаписываю его."; fi
if [ -e "$APP" ] && ! known "$APP"; then fail "По пути установки находится другое приложение. Не изменяю его."; fi
printf '\nHome Flow V22.3 candidate\n'
REPLACE=0
if compatible "$APP"; then
 BEFORE="$(digest "$APP")"; printf 'Системный модуль уже установлен. Оставляю его без изменений.\n'
else
 REPLACE=1
 known "$SRC" || fail "В архиве нет системного модуля."
 STAGE="$(mktemp -d "$HOME/Applications/.homeflow-stage.XXXXXX")"
 NEW="$STAGE/Home Flow.app"
 ditto "$SRC" "$NEW"
 test "$(plist "$NEW" HomeFlowHostProtocol)" = 22.3
 test -x "$NEW/Contents/MacOS/HomeFlow"
 xattr -dr com.apple.quarantine "$NEW" 2>/dev/null || true
 codesign --force --deep --sign - "$NEW"
 codesign --verify --deep --strict "$NEW"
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
printf 'Останавливаю прежние процессы Home Flow…\n'
pkill -x HomeFlow 2>/dev/null || true
for i in {1..40}; do pgrep -x HomeFlow >/dev/null || break; sleep .1; done
if pgrep -x HomeFlow >/dev/null; then fail "Не удалось остановить прежний Home Flow."; fi
if [ "$REPLACE" = 1 ]; then
 if [ -e "$APP" ]; then APP_BACKUP="$BACKUPS/Host-$(date +%Y%m%d-%H%M%S)-$$.bundle-backup"; mv "$APP" "$APP_BACKUP"; fi
 if ! mv "$NEW" "$APP"; then [ -z "$APP_BACKUP" ] || mv "$APP_BACKUP" "$APP"; fail "Не удалось установить хост."; fi
fi
restore_ui(){ for name in index.html index.html.sha256; do if [ -f "$UI_BACKUP/$name" ]; then cp -p "$UI_BACKUP/$name" "$UI/"; else rm -f "$UI/$name"; fi; done; }
if ! mv -f "$TMP/index.html" "$UI/index.html" || ! mv -f "$TMP/index.html.sha256" "$UI/index.html.sha256"; then
 restore_ui
 if [ -n "$APP_BACKUP" ]; then mv "$APP" "$BACKUPS/Failed-$$.bundle-backup"; mv "$APP_BACKUP" "$APP"; fi
 fail "Не удалось обновить интерфейс."
fi
LSR="/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister"
ARCHIVE="$(mktemp -d "$BACKUPS/Old-versions.XXXXXX")"
COUNT=0; SKIPPED=0
archive_old(){
 local old="$1" target
 [ "$old" != "$APP" ] || return 0
 known "$old" || return 0
 migrate "$old"
 target="$ARCHIVE/$(basename "$old" .app)-$COUNT.bundle-backup"
 if [ -x "$LSR" ]; then "$LSR" -u "$old" >/dev/null 2>&1 || true; fi
 if mv "$old" "$target" 2>/dev/null; then COUNT=$((COUNT+1)); printf 'Старая копия сохранена: %s\n' "$old"
 else SKIPPED=$((SKIPPED+1)); printf 'Не удалось перенести (оставлена): %s\n' "$old" >&2
  if [ -x "$LSR" ]; then "$LSR" -f "$old" >/dev/null 2>&1 || true; fi
 fi
}
# Scan only known Home Flow names in Applications and previous release folders.
# A matching CFBundleIdentifier is mandatory; no unrelated files or downloads are deleted.
for root in "$HOME/Applications" /Applications "$HOME/Downloads"; do
 for old in "$root"/Home\ Flow*.app "$root"/HomeFlow*.app "$root"/Home-Flow*.app; do archive_old "$old"; done
done
for root in "$HOME"/Downloads/Home-Flow* "$HOME"/Downloads/Home\ Flow*; do
 [ -d "$root" ] && [ ! -L "$root" ] || continue
 case "$root" in *.app) continue;; esac
 for old in "$root"/Home\ Flow*.app "$root"/HomeFlow*.app "$root"/Home-Flow*.app; do archive_old "$old"; done
done
printf 'Старые копии перенесены в резерв: %s. Не удалось перенести: %s.\n' "$COUNT" "$SKIPPED"
if [ -x "$LSR" ]; then "$LSR" -f "$APP" >/dev/null 2>&1 || true; fi
codesign --verify --deep --strict "$APP" || fail "Подпись хоста не подтверждена."
if [ "$REPLACE" = 0 ]; then [ "$BEFORE" = "$(digest "$APP")" ] || fail "Подпись хоста неожиданно изменилась."; fi
# User-requested repair: reset ONLY Home Flow's two problematic TCC services.
# Mark each successful reset by host CDHash; never repeat on normal UI updates.
if [ "$MODE" = --repair-access ] || [ "$REPLACE" = 1 ]; then
 mkdir -p "$STATE/PermissionRepair"
 HASH="$(digest "$APP" | sed 's/^CDHash=//')"
 [[ "$HASH" =~ ^[0-9a-fA-F]+$ ]] || fail "Не удалось определить подпись."
 for service in Accessibility ScreenCapture AppleEvents; do
  marker="$STATE/PermissionRepair/$service-$HASH"
  if [ -f "$marker" ]; then printf '%s: сброс уже выполнен для этой подписи.\n' "$service"
  elif /usr/bin/tccutil reset "$service" "$ID"; then touch "$marker"
  else printf 'Не удалось сбросить %s для Home Flow. Остальные программы не затронуты.\n' "$service" >&2; fi
 done
fi
install -m 755 "$HERE/Открыть Home Flow.command" "$LAUNCHER"
xattr -d com.apple.quarantine "$LAUNCHER" 2>/dev/null || true
if ! open "$APP"; then fail "macOS не приняла запуск. Открой ярлык на рабочем столе после проверки."; fi
ready(){ curl --noproxy '*' -fsS --max-time 1 http://127.0.0.1:8766/ 2>/dev/null | grep -F '<title>Home Flow V22.3 candidate</title>' >/dev/null; }
STARTED=0
for i in {1..30}; do if ready; then STARTED=1; break; fi; sleep .3; done
if [ "$STARTED" = 0 ]; then fail "Не получен ответ V22.3 candidate. Журнал: $STATE/startup.log. Не выдаю установку за успешную."; fi
printf '\nHome Flow V22.3 candidate установлен и отвечает.\n'
printf 'Запуск в дальнейшем: рабочий стол → Открыть Home Flow.command\n'
printf 'Единственное приложение: %s\n' "$APP"
printf 'Старые вкладки Home Flow в Chrome закрой; используй новую V22.3 candidate.\n'
printf 'В новой вкладке разреши управление компьютером и просмотр экрана, затем нажми «Проверить доступ».\n'
