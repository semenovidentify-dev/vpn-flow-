#!/bin/bash
# CI-only packaging. This script never installs or launches Home Flow.
set -euo pipefail
umask 077
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
HERE="$(cd "$(dirname "$0")" && pwd)"
[ "$#" = 3 ] || { echo "Usage: package-candidate.sh verified-binary output-directory build-label"; exit 1; }
BINARY="$1"
P="$2"
LABEL="$3"
[ "$(uname -s)" = Darwin ] && [ "$(uname -m)" = arm64 ]
[[ "$LABEL" =~ ^CI-[0-9]+-[0-9a-f]{12}$ ]]
[ -f "$BINARY" ] && [ ! -L "$BINARY" ] && [ -x "$BINARY" ]
[ "$(/usr/bin/lipo -archs "$BINARY")" = arm64 ]
[ ! -e "$P" ] && [ ! -L "$P" ]
mkdir "$P"
SRC="$P/Home Flow.host-bundle"
mkdir -p "$SRC/Contents/MacOS" "$SRC/Contents/Resources"
install -m 755 "$BINARY" "$SRC/Contents/MacOS/HomeFlow"
install -m 644 "$HERE/Info.plist" "$SRC/Contents/Info.plist"
/usr/bin/plutil -lint "$SRC/Contents/Info.plist"
[ "$(/usr/libexec/PlistBuddy -c 'Print CFBundleIdentifier' "$SRC/Contents/Info.plist")" = media.semenov.homeflow ]
[ "$(/usr/libexec/PlistBuddy -c 'Print HomeFlowHostProtocol' "$SRC/Contents/Info.plist")" = 24.1 ]
python3 "$HERE/make_icon.py" "$SRC/Contents/Resources/HomeFlow.icns" "$SRC/Contents/Resources/HomeFlow.iconset"
/usr/bin/iconutil -c icns "$SRC/Contents/Resources/HomeFlow.iconset" -o "$SRC/Contents/Resources/HomeFlow.icns"
rm -r "$SRC/Contents/Resources/HomeFlow.iconset"
# Reuse the existing identity/protocol; ad hoc is not notarization and does
# not prove the owner's TCC authorization survives a future install.
/usr/bin/codesign --force --sign - --timestamp=none "$SRC"
/usr/bin/codesign --verify --deep --strict -R='identifier "media.semenov.homeflow"' "$SRC"
install -m 644 "$HERE/index.html" "$P/Voice UI.html"
install -m 755 "$HERE/repair-install.command" "$P/Install Home Flow.command"
install -m 755 "$HERE/launch-homeflow.command" "$P/Открыть Home Flow.command"
install -m 755 "$HERE/install-guided.command" "$P/Установить Home Flow.command"
install -m 755 "$HERE/install-finder.command" "$P/Установить без пароля.command"
install -m 755 "$HERE/diagnose-installed.command" "$P/Диагностика Home Flow.command"
install -m 755 "$HERE/../homeflow-core-module-05/Permission Snapshot.command" "$P/Permission Snapshot.command"
install -m 644 "$HERE/INSTALL_GUIDED_RU.txt" "$P/Инструкция.txt"
printf '%s\n' "$LABEL" > "$P/BUILD.txt"
cat > "$P/CANDIDATE.txt" <<'EOF'
CI package preflight candidate. Public embedded UI only, not the owner's private voice library.
Ad hoc sealed bundle; no notarization, deployment, actual owner permissions or runtime acceptance.
Do not install this package until the private UI is integrated and the owner explicitly approves testing.
EOF
cat > "$P/Проверить пакет.command" <<'EOF'
#!/bin/bash
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
exec /bin/bash "$HERE/Install Home Flow.command" --check
EOF
chmod 755 "$P/Проверить пакет.command"
cat > "$P/Проверить разрешения перед обновлением.command" <<'EOF'
#!/bin/bash
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
exec /bin/bash "$HERE/Install Home Flow.command" --check-update
EOF
chmod 755 "$P/Проверить разрешения перед обновлением.command"
(
 cd "$P"
 # Exact allowlist: never copy or package any local credential.
 shasum -a 256 "Voice UI.html" "Install Home Flow.command" "Открыть Home Flow.command" \
   "Установить Home Flow.command" "Установить без пароля.command" "Диагностика Home Flow.command" \
   "Permission Snapshot.command" "Инструкция.txt" "BUILD.txt" "CANDIDATE.txt" "Проверить пакет.command" "Проверить разрешения перед обновлением.command" \
   "Home Flow.host-bundle/Contents/MacOS/HomeFlow" "Home Flow.host-bundle/Contents/Info.plist" \
   "Home Flow.host-bundle/Contents/Resources/HomeFlow.icns" "Home Flow.host-bundle/Contents/_CodeSignature/CodeResources" > Package.sha256
 shasum -a 256 -c Package.sha256
 for s in ./*.command; do /bin/bash -n "$s"; done
)
test ! -e "$SRC/Contents/Resources/gemini.key"
/bin/bash "$P/Install Home Flow.command" --check
printf 'Candidate package preflight passed. No application launched or installed.\n'
