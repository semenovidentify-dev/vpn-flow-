#!/usr/bin/env bash
# Run on the owner's trusted Mac. Never run this script in CI.
set -euo pipefail
umask 077
repo="semenovidentify-dev/vpn-flow-"
dir="$HOME/.vpnflow-signing"
for command in gh keytool openssl shasum base64; do
  command -v "$command" >/dev/null || { echo "Missing required command: $command" >&2; exit 1; }
done
gh auth status >/dev/null 2>&1 || { echo "Run gh auth login first." >&2; exit 1; }
remote_secrets="$(gh secret list --repo "$repo" --json name --jq '.[].name')"
remote_vars="$(gh variable list --repo "$repo" --json name,value --jq '.[] | select(.name == "VPNFLOW_SIGNING_CERT_SHA256") | .value')"
if [[ ! -e "$dir" ]]; then
  if [[ -n "$remote_vars" ]] || grep -q '^VPNFLOW_SIGNING_' <<<"$remote_secrets"; then
    echo "Remote signing configuration already exists. Restore its original local key; refusing replacement." >&2
    exit 1
  fi
  mkdir -m 700 "$dir"
  openssl rand -hex 32 > "$dir/password"
  export VPNFLOW_SIGNING_PASSWORD="$(cat "$dir/password")"
  keytool -genkeypair -storetype PKCS12 -keystore "$dir/vpnflow.p12" \
    -storepass:env VPNFLOW_SIGNING_PASSWORD -keypass:env VPNFLOW_SIGNING_PASSWORD \
    -alias vpnflow -keyalg RSA -keysize 3072 -validity 10000 -dname "CN=VPN Flow"
fi
[[ -f "$dir/vpnflow.p12" && -f "$dir/password" ]] || {
  echo "Incomplete local key directory; recover existing key, do not overwrite." >&2; exit 1;
}
chmod 700 "$dir"
chmod 600 "$dir/vpnflow.p12" "$dir/password"
export VPNFLOW_SIGNING_PASSWORD="$(cat "$dir/password")"
trap 'unset VPNFLOW_SIGNING_PASSWORD' EXIT
fingerprint="$(keytool -exportcert -alias vpnflow -keystore "$dir/vpnflow.p12" \
  -storepass:env VPNFLOW_SIGNING_PASSWORD | shasum -a 256 | awk '{print $1}')"
[[ "$fingerprint" =~ ^[0-9a-f]{64}$ ]]
if [[ -n "$remote_vars" && "$remote_vars" != "$fingerprint" ]]; then
  echo "Certificate mismatch. Refusing to replace established signing identity." >&2; exit 1
fi
if [[ -z "$remote_vars" ]] && grep -q '^VPNFLOW_SIGNING_' <<<"$remote_secrets"; then
  echo "Existing signing secrets have no certificate pin. Verify them manually; refusing overwrite." >&2; exit 1
fi
# Pin first, so an interrupted upload may be resumed only with this same key.
printf '%s' "$fingerprint" | gh variable set VPNFLOW_SIGNING_CERT_SHA256 --repo "$repo"
base64 < "$dir/vpnflow.p12" | tr -d '\r\n' | gh secret set VPNFLOW_SIGNING_KEYSTORE_B64 --repo "$repo"
printf '%s' "$VPNFLOW_SIGNING_PASSWORD" | gh secret set VPNFLOW_SIGNING_PASSWORD --repo "$repo"
printf '%s\n' "$fingerprint" > "$dir/certificate.sha256"
echo "Signing configured. Back up $dir securely, outside the repository. Never share the password or keystore."
