#!/usr/bin/env bash
# Host only. Never stops, clears or recompiles the normal VPN Flow package.
set -euo pipefail

package=org.proofkit.app.vpnflowcapture
receiver="$package/androidx.profileinstaller.ProfileInstallReceiver"
usage() {
  printf '%s\n' "Usage: bash tools/pixel10_art_capture.sh prepare" \
    "       bash tools/pixel10_art_capture.sh collect OUTPUT_DIRECTORY" \
    "Only the isolated capture APK is affected. Disconnect the VPN first."
}
case "${1:-}" in
  prepare) [[ $# == 1 ]] || { usage; exit 2; } ;;
  collect) [[ $# == 2 && -n "$2" ]] || { usage; exit 2; } ;;
  *) usage; exit 2 ;;
esac
command -v adb >/dev/null || { echo "ADB not installed" >&2; exit 1; }
adb get-state | grep -Fx device
sdk="$(adb shell getprop ro.build.version.sdk | tr -d '\r')"
[[ "$sdk" =~ ^[0-9]+$ && "$sdk" -ge 34 ]] || {
  echo "Android API 34+ required" >&2; exit 1;
}
adb shell pm path "$package" | grep '^package:'
# Capture package only; never modify a user's working normal VPN.
broadcast() {
  local result
  result="$(adb shell am broadcast -a "$1" -n "$receiver" "${@:2}")"
  printf '%s\n' "$result"
  # ProfileInstaller result codes: 10=skip file written, 12=save signalled.
  local expected
  case "$1" in
    *.SKIP_FILE) expected=10 ;;
    *.SAVE_PROFILE) expected=12 ;;
    *) return 1 ;;
  esac
  printf '%s\n' "$result" | tr -d '\r' | grep -Eq "result=$expected([,[:space:]]|$)"
}
case "$1" in
  prepare)
    broadcast androidx.profileinstaller.action.SKIP_FILE --es EXTRA_SKIP_FILE_OPERATION WRITE_SKIP_FILE
    adb shell am force-stop "$package"
    adb shell cmd package compile -f -m verify "$package" | grep -Fx Success
    adb shell pm art clear-app-profiles "$package"
    echo "Ready: manually launch the capture APK and exercise your usual UI journeys."
    echo "Disconnect its VPN before collecting; do not run two VPN apps concurrently."
    ;;
  collect)
    out="$2"
    mkdir -p "$out"
    [[ ! -e "$out/baseline-prof.txt" ]] || { echo "Output already exists; choose a fresh directory" >&2; exit 1; }
    adb shell pidof "$package" >/dev/null || { echo "Launch the capture app before collecting" >&2; exit 1; }
    sleep 5
    broadcast androidx.profileinstaller.action.SAVE_PROFILE
    sleep 1
    adb shell am force-stop "$package"
    adb shell pm dump-profiles --dump-classes-and-methods "$package"
    tmp="$(mktemp "$out/.baseline-prof.XXXXXX")"
    trap 'rm -f "$tmp"' EXIT
    adb pull "/data/misc/profman/$package-primary.prof.txt" "$tmp"
    test -s "$tmp"
    # Fail on a diagnostic instead of treating it as profile rules.
    grep -Eq '^[HSP]*L[^;]+;' "$tmp"
    mv "$tmp" "$out/baseline-prof.txt"
    adb shell getprop ro.product.model > "$out/device-model.txt"
    printf '%s\n' "$sdk" > "$out/android-api.txt"
    adb shell dumpsys package "$package" | grep -m 1 'versionName=' > "$out/capture-version.txt"
    echo "Captured rules saved for review. Not automatically added to production."
    ;;
esac
