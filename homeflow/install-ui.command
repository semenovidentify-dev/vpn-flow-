#!/bin/bash
set -euo pipefail
umask 077
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
HERE="$(cd "$(dirname "$0")" && pwd)"
STATE="$HOME/Library/Application Support/Home Flow"
APP="$HOME/Applications/Home Flow.app"
UI="$STATE/UI"
fail(){ printf 'Home Flow: %s\n' "$*" >&2; exit 1; }
[ "$(uname -s)" = Darwin ] || fail "Требуется macOS."
[ "$(/usr/libexec/PlistBuddy -c 'Print HomeFlowHostProtocol' "$APP/Contents/Info.plist")" = 22.1 ] || fail "Требуется установленный V22."
codesign --verify --deep --strict "$APP" || fail "Подпись хоста не подтверждена."
(cd "$HERE" && shasum -a 256 -c "Voice UI.sha256") || fail "Архив повреждён."
grep -Fq '<meta name="homeflow-host" content="22.1">' "$HERE/Voice UI.html" || fail "Несовместимый интерфейс."
[ ! -L "$UI" ] || fail "Папка интерфейса является ссылкой."
mkdir -p "$UI" "$STATE/Backups"; chmod 700 "$UI"
TMP="$(mktemp -d "$UI/.update.XXXXXX")"; trap 'rm -rf "$TMP"' EXIT
install -m 600 "$HERE/Voice UI.html" "$TMP/index.html"
shasum -a 256 "$TMP/index.html" | awk '{print $1}' > "$TMP/index.html.sha256"; chmod 600 "$TMP/index.html.sha256"
BACKUP="$(mktemp -d "$STATE/Backups/UI.XXXXXX")"
for name in index.html index.html.sha256; do [ ! -f "$UI/$name" ] || cp -p "$UI/$name" "$BACKUP/"; done
BEFORE="$(codesign -dv --verbose=4 "$APP" 2>&1 | grep '^CDHash=')"
pkill -x HomeFlow 2>/dev/null || true
for i in {1..40}; do pgrep -x HomeFlow >/dev/null || break; sleep .1; done
if pgrep -x HomeFlow >/dev/null; then fail "Не удалось остановить Home Flow."; fi
restore(){ for name in index.html index.html.sha256; do if [ -f "$BACKUP/$name" ]; then cp -p "$BACKUP/$name" "$UI/"; else rm -f "$UI/$name"; fi; done; }
if ! mv -f "$TMP/index.html" "$UI/index.html" || ! mv -f "$TMP/index.html.sha256" "$UI/index.html.sha256"; then restore; open "$APP" || true; fail "Не удалось обновить интерфейс."; fi
if ! open "$APP"; then restore; open "$APP" || true; fail "Не удалось открыть приложение."; fi
AFTER="$(codesign -dv --verbose=4 "$APP" 2>&1 | grep '^CDHash=')"
[ "$BEFORE" = "$AFTER" ] || fail "Подпись изменилась вне установщика."
printf 'Интерфейс V22.1 установлен. Подписанный хост не изменён.\n'
