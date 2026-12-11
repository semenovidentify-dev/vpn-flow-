#!/usr/bin/env bash
# Builds "Sales Flow Server Lab.app" (Apple Silicon, no Rosetta) and dist/SalesFlow-ServerLab-arm64.zip.
# Needs: macOS arm64, Python 3.12 (arm64).
# Explicit SALESFLOW_EMBED_API=1 is required to embed TG_API_ID / TG_API_HASH;
# if not, the app asks for them once at first start (recommended for a publicly downloadable build).
set -euo pipefail
cd "$(dirname "$0")/.."
[ "$(uname -m)" = "arm64" ] || { echo "Build must run on Apple Silicon (arm64)"; exit 1; }

python3 -m venv .venv-build
source .venv-build/bin/activate
pip install --upgrade pip
pip install -r requirements.txt pyinstaller
python --version
python -m pip freeze | tee /tmp/salesflow-build-requirements.txt
python -m sf selftest

echo "== tests =="
python -m unittest discover -s tests -t .

trap 'rm -f sf/_build_secrets.py' EXIT
if [ "${SALESFLOW_EMBED_API:-0}" = "1" ]; then
  echo "Server Lab must not embed API credentials"; exit 1
  [ -n "${TG_API_ID:-}" ] && [ -n "${TG_API_HASH:-}" ] || { echo "Explicit embedding requires both API credentials"; exit 1; }
  echo "== embedding Telegram API credentials (never committed) =="
  python - <<'PY'
import os
open("sf/_build_secrets.py", "w").write(
    f"TG_API_ID = {int(os.environ['TG_API_ID'])}\nTG_API_HASH = {os.environ['TG_API_HASH']!r}\n")
PY
else
  rm -f sf/_build_secrets.py
  echo "== no API credentials embedded: the app will ask for them once =="
fi

echo "== freeze =="
rm -rf build dist
pyinstaller --noconfirm --clean --onedir --paths "$PWD" --name salesflowd \
  --collect-submodules telethon --collect-submodules aiohttp --collect-all segno \
  --add-data "sf/static:sf/static" --add-data "sf/data:sf/data" packaging/entry.py

APP="dist/Sales Flow Server Lab.app"
VERSION="$(python -c 'import sf; print(sf.__version__)')"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cp -R dist/salesflowd "$APP/Contents/Resources/salesflowd"
echo "== icon =="
ICON_TMP="$(mktemp -d)"; ICONSET="$ICON_TMP/AppIcon.iconset"; mkdir -p "$ICONSET"
python packaging/make_icon.py "$ICON_TMP/icon.png"
for sz in 16 32 128 256 512; do
  sips -z $sz $sz "$ICON_TMP/icon.png" --out "$ICONSET/icon_${sz}x${sz}.png" >/dev/null
  sips -z $((sz*2)) $((sz*2)) "$ICON_TMP/icon.png" --out "$ICONSET/icon_${sz}x${sz}@2x.png" >/dev/null
done
iconutil -c icns "$ICONSET" -o "$APP/Contents/Resources/AppIcon.icns"
rm -rf "$ICON_TMP"
swiftc -O -target arm64-apple-macos13.0 packaging/launcher.swift -o "$APP/Contents/MacOS/SalesFlow"
chmod +x "$APP/Contents/MacOS/SalesFlow"
BUNDLE_VERSION="${VERSION%%-*}"
cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleName</key><string>Sales Flow Server Lab</string>
<key>CFBundleDisplayName</key><string>Sales Flow Server Lab</string>
<key>CFBundleIdentifier</key><string>app.salesflow.serverlab</string>
<key>CFBundleExecutable</key><string>SalesFlow</string>
<key>CFBundleIconFile</key><string>AppIcon</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleShortVersionString</key><string>${BUNDLE_VERSION}</string>
<key>CFBundleVersion</key><string>${BUNDLE_VERSION}</string>
<key>LSUIElement</key><true/>
<key>LSMinimumSystemVersion</key><string>13.0</string>
<key>LSApplicationCategoryType</key><string>public.app-category.business</string>
</dict></plist>
PLIST

echo "== ad-hoc sign (no Developer ID: Gatekeeper will ask once, see docs/INSTALL.md) =="
codesign --force --deep --sign - "$APP"
plutil -lint "$APP/Contents/Info.plist"
codesign --verify --deep --strict --verbose=2 "$APP"

echo "== verify architecture =="
for f in "$APP/Contents/Resources/salesflowd/salesflowd" "$APP/Contents/MacOS/SalesFlow"; do file "$f"; done
test "$(lipo -archs "$APP/Contents/MacOS/SalesFlow")" = arm64
file "$APP/Contents/Resources/salesflowd/salesflowd" | grep -q arm64 || { echo "NOT arm64"; exit 1; }
if file "$APP/Contents/Resources/salesflowd/salesflowd" | grep -q x86_64; then echo "contains x86_64 (Rosetta risk)"; exit 1; fi

echo "== smoke test of the frozen binary =="
BIN="$APP/Contents/Resources/salesflowd/salesflowd"
"$BIN" selftest
TMP="$(mktemp -d)"; PORT=48991
PID=""
cleanup() { if [ -n "$PID" ]; then kill -TERM "$PID" 2>/dev/null || true; wait "$PID" 2>/dev/null || true; fi; rm -rf "$TMP"; rm -f sf/_build_secrets.py; }
trap cleanup EXIT
SALESFLOW_HOME="$TMP" SALESFLOW_PORT=$PORT "$BIN" run >"$TMP/out.log" 2>&1 &
PID=$!
for i in $(seq 1 40); do curl -s -o /dev/null "http://127.0.0.1:$PORT/" && break; sleep 0.5; done
TOKEN="$(python -c "import json,sys;print(json.load(open('$TMP/secrets.json'))['web_token'])")"
curl -sf -H "Cookie: sf_token=$TOKEN" "http://127.0.0.1:$PORT/api/state" | tee "$TMP/state.json"
python -c "import json;d=json.load(open('$TMP/state.json'));assert d['version']=='$VERSION', d"
kill -TERM "$PID"; wait "$PID"; PID=""
grep -q -E "AA[A-Za-z0-9_-]{30,}" "$TMP"/logs/*.log 2>/dev/null && { echo "token-like string in log!"; exit 1; }
rm -rf "$TMP"

echo "== zip =="
ditto -c -k --sequesterRsrc --keepParent "$APP" dist/SalesFlow-ServerLab-arm64.zip
(cd dist && shasum -a 256 SalesFlow-ServerLab-arm64.zip | tee SalesFlow-ServerLab-arm64.zip.sha256)
cp /tmp/salesflow-build-requirements.txt dist/requirements-resolved.txt
echo "OK: dist/SalesFlow-ServerLab-arm64.zip"
