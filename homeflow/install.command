#!/bin/bash
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
STATE="$HOME/Library/Application Support/Home Flow"
DEST="$HOME/Applications/Home Flow.app"
SRC="$HERE/Home Flow 21.app"
mkdir -p "$STATE" "$HOME/Applications"
if [ ! -d "$SRC" ]; then
  echo "Распакуй Home-Flow-21.zip вместе с приложением и установщиком."
  exit 1
fi
# Migrate existing key only; never print it or require a key on the command line.
if [ ! -s "$STATE/gemini.key" ]; then
  for P in "$DEST/Contents/Resources/gemini.key" "$HOME"/Downloads/Home\ Flow*.app/Contents/Resources/gemini.key "$HOME"/Downloads/Home\ Flow/Home\ Flow*.app/Contents/Resources/gemini.key "$HOME"/Applications/Home\ Flow*.app/Contents/Resources/gemini.key /Applications/Home\ Flow*.app/Contents/Resources/gemini.key; do
    if [ -s "$P" ]; then
      install -m 600 "$P" "$STATE/gemini.key"
      break
    fi
  done
fi
STAGE="$(mktemp -d "$HOME/Applications/.homeflow-install.XXXXXX")"
trap 'rm -rf "$STAGE"' EXIT
APP="$STAGE/Home Flow.app"
ditto "$SRC" "$APP"
test -x "$APP/Contents/MacOS/HomeFlow"
test "$(/usr/libexec/PlistBuddy -c 'Print CFBundleIdentifier' "$APP/Contents/Info.plist")" = "media.semenov.homeflow"
test "$(/usr/libexec/PlistBuddy -c 'Print CFBundleVersion' "$APP/Contents/Info.plist")" = "21"
if [ -d "$APP/Contents/Resources/HomeFlow.iconset" ]; then
  /usr/bin/iconutil -c icns "$APP/Contents/Resources/HomeFlow.iconset" -o "$APP/Contents/Resources/HomeFlow.icns"
  rm -r "$APP/Contents/Resources/HomeFlow.iconset"
fi
xattr -cr "$APP"
bash "$HERE/HomeFlow-Signing.command" --sign-app "$APP"
codesign --verify --deep --strict "$APP"
pkill -x HomeFlow 2>/dev/null || true
for i in {1..30}; do pgrep -x HomeFlow >/dev/null || break; sleep 0.1; done
if pgrep -x HomeFlow >/dev/null; then echo "Старая версия ещё работает; останови её."; exit 1; fi
# Preserve previous installation outside Applications, not as a registered .app.
# Old installations from earlier releases are intentionally not removed automatically.
BACKUP=""
if [ -e "$DEST" ]; then
  mkdir -p "$STATE/Backups"
  BACKUP="$STATE/Backups/Home Flow previous $(date +%Y%m%d-%H%M%S)-$$.bundle-backup"
  mv "$DEST" "$BACKUP"
fi
if ! mv "$APP" "$DEST"; then
  if [ -n "$BACKUP" ] && [ ! -e "$DEST" ]; then mv "$BACKUP" "$DEST"; fi
  exit 1
fi
touch "$DEST"
LSREGISTER="/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister"
if [ -x "$LSREGISTER" ]; then "$LSREGISTER" -f "$DEST" >/dev/null 2>&1 || true; fi
open "$DEST"
echo "Home Flow 21 установлен. Ключ и настройки находятся в постоянном хранилище."
