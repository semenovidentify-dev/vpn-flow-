#!/usr/bin/env bash
set -euo pipefail
umask 077
dist="$1"
version="$2"
code="$3"
pins="$4"
keydir="$(mktemp -d)"
trap 'rm -rf "$keydir"; unset TEMP_SIGNING_PASSWORD' EXIT
if [ "${AWG_SIGNING_MODE:-lab}" = owner ]; then
  test -n "${AWG_OWNER_KEY_B64:-}" && test -n "${AWG_OWNER_SIGN_PASSWORD:-}" && test -n "${AWG_OWNER_SIGN_ALIAS:-}" && test -n "${AWG_OWNER_CERT_SHA256:-}"
  [[ "$AWG_OWNER_SIGN_ALIAS" =~ ^[A-Za-z0-9._-]{1,64}$ ]]
  [[ "$AWG_OWNER_CERT_SHA256" =~ ^[0-9a-f]{64}$ ]]
  export TEMP_SIGNING_PASSWORD="$AWG_OWNER_SIGN_PASSWORD"
  alias="$AWG_OWNER_SIGN_ALIAS"
  printf '%s' "$AWG_OWNER_KEY_B64" | base64 -d > "$keydir/test.p12"
  printf '%s\n' 'OWNER-PROVISIONED RC SIGNING; catalog and APK can update same-package, same-certificate installations. No publication performed.' > "$dist/signing-mode.txt"
else
  export TEMP_SIGNING_PASSWORD="$(openssl rand -hex 32)"
  echo "::add-mask::$TEMP_SIGNING_PASSWORD"
  alias=awg-rc-lab
  keytool -genkeypair -storetype PKCS12 -keystore "$keydir/test.p12" -storepass:env TEMP_SIGNING_PASSWORD -keypass:env TEMP_SIGNING_PASSWORD -alias "$alias" -keyalg RSA -keysize 3072 -validity 365 -dname "CN=Obhodus AWG RC Temporary Test"
  printf '%s\n' 'DISPOSABLE RC TEST SIGNER; same-build synthetic update proof only. New independent CI runs cannot update this APK without the same owner-provisioned RC key. No production signer or publication.' > "$dist/signing-mode.txt"
fi
keytool -exportcert -keystore "$keydir/test.p12" -storetype PKCS12 -storepass:env TEMP_SIGNING_PASSWORD -alias "$alias" -file "$dist/signer.der"
if [ "${AWG_SIGNING_MODE:-lab}" = owner ]; then
  echo "$AWG_OWNER_CERT_SHA256  $dist/signer.der" | sha256sum -c
fi
apk="$dist/Obhodus-$version-AWG-RC-arm64.apk"
signer="$ANDROID_HOME/build-tools/36.0.0/apksigner"
align="$ANDROID_HOME/build-tools/36.0.0/zipalign"
"$align" -f -P 16 4 "$dist/VPNFlow-unsigned.apk" "$keydir/aligned.apk"
"$signer" sign --ks "$keydir/test.p12" --ks-key-alias "$alias" --ks-pass env:TEMP_SIGNING_PASSWORD --key-pass env:TEMP_SIGNING_PASSWORD --out "$apk" "$keydir/aligned.apk"
"$signer" verify --verbose --print-certs "$apk" | tee "$dist/signature.txt"
grep -Fx 'Number of signers: 1' "$dist/signature.txt"
python3 ghostlane-ui/awg-lab/update/make_catalog.py "$pins" "$apk" "$dist/signer.der" org.proofkit.app.vpnflowpixel36updateawg "$version" "$code" "$keydir/catalog-payload"
java ghostlane-ui/awg-lab/update/SignCatalog.java "$keydir/test.p12" "$alias" "$keydir/catalog-payload" "$dist/catalog.awg"
rm -f "$dist/VPNFlow-unsigned.apk"
(cd "$dist" && zip -0 verified-update-bundle.zip catalog.awg "$(basename "$apk")")
echo AWG_COMPLETE_APK_AND_SIGNED_CATALOG_CREATED
