#!/bin/bash
# Home Flow stable host installer. No certificate, no TCC reset, no administrator privileges.
set -euo pipefail
umask 077
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
HERE="$(cd "$(dirname "$0")" && pwd)"
STATE="$HOME/Library/Application Support/Home Flow"
DEST="$HOME/Applications/Home Flow.app"
SRC="$HERE/Home Flow 22.app"
PROTOCOL="22.1"
UI="$STATE/UI"
BACKUPS="$STATE/Backups"
STAGE=""; UI_TEMP=""; UI_BACKUP=""; APP_BACKUP=""
cleanup(){ [ -z "$STAGE" ] || rm -rf "$STAGE"; [ -z "$UI_TEMP" ] || rm -rf "$UI_TEMP"; }
trap cleanup EXIT
fail(){ printf '\nHome Flow: %s\n' "$*" >&2; exit 1; }
[ "$(uname -s)" = Darwin ] || fail "Требуется macOS."
[ "$(uname -m)" = arm64 ] || fail "Эта сборка для Apple Silicon."
[ -f "$HERE/Voice UI.html" ] && [ -f "$HERE/Voice UI.sha256" ] || fail "Распакуй архив целиком."
(cd "$HERE" && shasum -a 256 -c "Voice UI.sha256") || fail "Архив повреждён."
grep -Fq '<meta name="homeflow-host" content="22.1">' "$HERE/Voice UI.html" || fail "Несовместимый интерфейс."
[ "$(wc -c < "$HERE/Voice UI.html")" -le 2097152 ] || fail "Интерфейс слишком большой."
mkdir -p "$STATE" "$HOME/Applications" "$BACKUPS"
[ ! -L "$UI" ] || fail "Папка интерфейса является ссылкой."
mkdir -p "$UI"; chmod 700 "$UI"
# Migrate a key only if permanent state is missing. Never echo or overwrite an existing key.
if [ ! -s "$STATE/gemini.key" ]; then
 for P in "$DEST/Contents/Resources/gemini.key" "$HOME"/Downloads/Home\ Flow*.app/Contents/Resources/gemini.key "$HOME"/Downloads/Home\ Flow/Home\ Flow*.app/Contents/Resources/gemini.key "$HOME"/Applications/Home\ Flow*.app/Contents/Resources/gemini.key /Applications/Home\ Flow*.app/Contents/Resources/gemini.key; do
  [ -s "$P" ] || continue
  install -m 600 "$P" "$STATE/gemini.key"; break
 done
fi
read_plist(){ /usr/libexec/PlistBuddy -c "Print $2" "$1/Contents/Info.plist" 2>/dev/null; }
MODE=full
if [ -d "$DEST" ] && [ ! -L "$DEST" ] && [ "$(read_plist "$DEST" CFBundleIdentifier || true)" = "media.semenov.homeflow" ] && [ "$(read_plist "$DEST" HomeFlowHostProtocol || true)" = "$PROTOCOL" ]; then
 codesign --verify --deep --strict "$DEST" || fail "Установленный хост повреждён. Не заменяю его автоматически."
 MODE=ui
fi
if [ "$MODE" = full ]; then
 [ -d "$SRC" ] && [ ! -L "$SRC" ] || fail "В архиве отсутствует стабильный хост."
 STAGE="$(mktemp -d "$HOME/Applications/.homeflow-install.XXXXXX")"
 APP="$STAGE/Home Flow.app"
 ditto "$SRC" "$APP"
 test -x "$APP/Contents/MacOS/HomeFlow"
 test "$(read_plist "$APP" CFBundleIdentifier)" = "media.semenov.homeflow"
 test "$(read_plist "$APP" HomeFlowHostProtocol)" = "$PROTOCOL"
 test "$(read_plist "$APP" CFBundleVersion)" = "22"
 if [ -d "$APP/Contents/Resources/HomeFlow.iconset" ]; then
  /usr/bin/iconutil -c icns "$APP/Contents/Resources/HomeFlow.iconset" -o "$APP/Contents/Resources/HomeFlow.icns"
  rm -r "$APP/Contents/Resources/HomeFlow.iconset"
 fi
 # Remove download quarantine from this inspected local app only, not global policy.
 xattr -dr com.apple.quarantine "$APP" 2>/dev/null || true
 codesign --force --deep --sign - "$APP"
 codesign --verify --deep --strict "$APP"
 printf '%s\n' "Стабильный хост подготовлен. Разрешения потребуются один раз при переходе с V21."
else
 printf '%s\n' "Обновление интерфейса: подписанное приложение остаётся неизменным."
fi
UI_TEMP="$(mktemp -d "$UI/.update.XXXXXX")"
install -m 600 "$HERE/Voice UI.html" "$UI_TEMP/index.html"
shasum -a 256 "$UI_TEMP/index.html" | awk '{print $1}' > "$UI_TEMP/index.html.sha256"
chmod 600 "$UI_TEMP/index.html.sha256"
# Keep a rollback copy of the exact old UI. Stop only after all staging checks.
if [ -f "$UI/index.html" ] && [ -f "$UI/index.html.sha256" ]; then
 UI_BACKUP="$(mktemp -d "$BACKUPS/UI.XXXXXX")"
 cp -p "$UI/index.html" "$UI/index.html.sha256" "$UI_BACKUP/"
fi
pkill -x HomeFlow 2>/dev/null || true
for i in {1..40}; do pgrep -x HomeFlow >/dev/null || break; sleep .1; done
if pgrep -x HomeFlow >/dev/null; then fail "Предыдущая версия ещё работает. Закрой её и повтори установку."; fi
if [ "$MODE" = full ]; then
 if [ -e "$DEST" ]; then
  [ ! -L "$DEST" ] || fail "Приложение является ссылкой."
  APP_BACKUP="$BACKUPS/Home Flow previous $(date +%Y%m%d-%H%M%S)-$$.bundle-backup"
  mv "$DEST" "$APP_BACKUP"
 fi
 if ! mv "$APP" "$DEST"; then
  [ -z "$APP_BACKUP" ] || mv "$APP_BACKUP" "$DEST"
  fail "Не удалось заменить приложение. Предыдущая версия восстановлена."
 fi
 touch "$DEST"
 LSREGISTER="/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister"
 [ ! -x "$LSREGISTER" ] || "$LSREGISTER" -f "$DEST" >/dev/null 2>&1 || true
fi
restore_ui(){ if [ -n "$UI_BACKUP" ]; then cp -p "$UI_BACKUP/index.html" "$UI_BACKUP/index.html.sha256" "$UI/"; else rm -f "$UI/index.html" "$UI/index.html.sha256"; fi; }
if ! mv -f "$UI_TEMP/index.html" "$UI/index.html" || ! mv -f "$UI_TEMP/index.html.sha256" "$UI/index.html.sha256"; then
 restore_ui
 if [ -n "$APP_BACKUP" ]; then mv "$DEST" "$BACKUPS/failed-$(date +%s)-$$.bundle-backup"; mv "$APP_BACKUP" "$DEST"; fi
 fail "Не удалось установить интерфейс. Настройки не изменены."
fi
# Archive only old installer-created backup .apps, not other user apps or downloads.
for OLD in "$HOME"/Applications/Home\ Flow\ previous\ *.app; do
 [ -d "$OLD" ] && [ ! -L "$OLD" ] || continue
 [ "$(read_plist "$OLD" CFBundleIdentifier || true)" = "media.semenov.homeflow" ] || continue
 TARGET="$BACKUPS/$(basename "$OLD" .app)-$$.bundle-backup"
 [ ! -e "$TARGET" ] && mv "$OLD" "$TARGET" || true
done
if ! open "$DEST"; then
 restore_ui
 if [ -n "$APP_BACKUP" ]; then mv "$DEST" "$BACKUPS/failed-$(date +%s)-$$.bundle-backup"; mv "$APP_BACKUP" "$DEST"; open "$DEST" || true; fi
 fail "macOS не приняла запуск."
fi
printf '\nHome Flow установлен. Ключ, память и сценарии сохранены.\n'
if [ "$MODE" = full ]; then printf '%s\n' 'Один раз пройди мастер разрешений в Home Flow.'; else printf '%s\n' 'Подпись хоста не изменялась. Повторно разрешения выдавать не нужно, если macOS их не отозвала.'; fi
