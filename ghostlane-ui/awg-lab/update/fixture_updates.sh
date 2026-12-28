#!/usr/bin/env bash
set -euo pipefail
umask 077
d="$(mktemp -d)"
trap 'rm -rf "$d"; unset TEST_PASS' EXIT
export TEST_PASS="$(openssl rand -hex 32)"
echo "::add-mask::$TEST_PASS"
tools="$ANDROID_HOME/build-tools/36.0.0"
keytool -genkeypair -storetype PKCS12 -keystore "$d/test.p12" -storepass:env TEST_PASS -keypass:env TEST_PASS -alias fixture -keyalg RSA -keysize 3072 -validity 365 -dname "CN=Isolated AWG Update Fixture"
keytool -genkeypair -storetype PKCS12 -keystore "$d/wrong.p12" -storepass:env TEST_PASS -keypass:env TEST_PASS -alias fixture -keyalg RSA -keysize 3072 -validity 365 -dname "CN=Wrong Fixture Signer"
for v in 1 2 3 4; do
 cat > "$d/AndroidManifest.xml" <<XML
<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="org.proofkit.awgupdate.fixture" android:versionCode="$v" android:versionName="1.0.$v">
 <uses-sdk android:minSdkVersion="24" android:targetSdkVersion="35"/>
 <application android:hasCode="false" android:debuggable="true" android:label="AWG Update Fixture"/>
</manifest>
XML
 "$tools/aapt2" link -I "$ANDROID_HOME/platforms/android-35/android.jar" --manifest "$d/AndroidManifest.xml" -o "$d/unsigned.apk"
 "$tools/zipalign" -f 4 "$d/unsigned.apk" "$d/aligned.apk"
 key="$d/test.p12";if [ "$v" = 4 ];then key="$d/wrong.p12";fi
 "$tools/apksigner" sign --ks "$key" --ks-key-alias fixture --ks-pass env:TEST_PASS --key-pass env:TEST_PASS --out "$d/v$v.apk" "$d/aligned.apk"
 "$tools/apksigner" verify --verbose --print-certs "$d/v$v.apk" | grep -Fx 'Number of signers: 1'
 done
for v in 1 2 3; do "$tools/apksigner" verify --print-certs "$d/v$v.apk" | grep 'certificate SHA-256 digest:' > "$d/cert$v";done
cmp "$d/cert1" "$d/cert2";cmp "$d/cert2" "$d/cert3"
adb install "$d/v1.apk" | grep -Fx Success
adb shell "run-as org.proofkit.awgupdate.fixture sh -c 'mkdir -p files && echo persistent-fixture-data > files/keeper'"
for v in 2 3;do
 adb install -r "$d/v$v.apk" | grep -Fx Success
 adb shell dumpsys package org.proofkit.awgupdate.fixture | grep -E "versionCode=$v([^0-9]|$)"
 adb shell run-as org.proofkit.awgupdate.fixture cat files/keeper | tr -d '\r' | grep -Fx persistent-fixture-data
done
if adb install -r "$d/v4.apk" > "$d/wrong.log" 2>&1;then echo WRONG_SIGNER_ACCEPTED;exit 1;fi
grep -E 'UPDATE_INCOMPATIBLE|SIGNATURE' "$d/wrong.log"
adb shell dumpsys package org.proofkit.awgupdate.fixture | grep -E 'versionCode=3([^0-9]|$)'
adb uninstall org.proofkit.awgupdate.fixture | grep -Fx Success
echo AWG_ANDROID_TWO_SEQUENTIAL_SAME_SIGNER_UPDATES_AND_WRONG_SIGNER_REFUSAL_PASS
