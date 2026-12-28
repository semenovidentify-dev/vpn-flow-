#!/usr/bin/env bash
set -euo pipefail
pins="$1"
version=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["go"]["tag"])' "$pins")
expected_sum=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["go"]["sum"])' "$pins")
expected_commit=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["go"]["commit"])' "$pins")
export GOPROXY=https://proxy.golang.org GOSUMDB=sum.golang.org GOTOOLCHAIN=local
go mod edit -require="github.com/amnezia-vpn/amneziawg-go/v3@$version"
# Explicitly check the independently recorded checksum in official Android source.
go mod download -json "github.com/amnezia-vpn/amneziawg-go/v3@$version" > "$RUNNER_TEMP/awg-module.json"
python3 - "$RUNNER_TEMP/awg-module.json" "$expected_sum" "$expected_commit" <<'PY'
import json,sys
m=json.load(open(sys.argv[1]))
assert m.get("Error")==None and m["Sum"]==sys.argv[2]
origin=m.get("Origin",{})
if "Hash" in origin: assert origin["Hash"]==sys.argv[3], origin
print("AWG_OFFICIAL_MODULE_CHECKSUM_PASS",m["Version"],m["Sum"])
PY
go mod tidy
test "$(go list -m -f '{{.Version}}' github.com/amnezia-vpn/amneziawg-go/v3)" = "$version"
go mod verify
go test -v -count=1 -timeout 120s ./... | tee "$RUNNER_TEMP/awg-go-tests.txt"
grep -F -- '--- PASS: TestPinnedAWGNetstackTCPUDP' "$RUNNER_TEMP/awg-go-tests.txt"
grep -F -- '--- PASS: TestProtectionGate' "$RUNNER_TEMP/awg-go-tests.txt"
grep -F -- '--- PASS: TestRoutingMatrix' "$RUNNER_TEMP/awg-go-tests.txt"
grep -F -- '--- PASS: TestDirectAWGHandshakeAndPayloadFixture' "$RUNNER_TEMP/awg-go-tests.txt"
go test -race -count=1 -timeout 120s -run 'TestDirect|TestUDPResponseFrame|TestIndependentUDPResponseFrames' ./... | tee -a "$RUNNER_TEMP/awg-go-tests.txt"
go test -bench BenchmarkUDPResponseFraming -benchmem -run '^
ndk="$ANDROID_HOME/ndk/$ANDROID_NDK_VERSION/toolchains/llvm/prebuilt/linux-x86_64/bin"
export GOOS=android GOARCH=arm64 CGO_ENABLED=1 CC="$ndk/aarch64-linux-android24-clang"
mkdir -p "$RUNNER_TEMP/awg-a" "$RUNNER_TEMP/awg-b"
go build -trimpath -buildvcs=false -buildmode=c-shared -ldflags="-s -w -extldflags=-Wl,-z,max-page-size=16384" -o "$RUNNER_TEMP/awg-a/libobhodus_awg_lab.so" ./jni
go build -trimpath -buildvcs=false -buildmode=c-shared -ldflags="-s -w -extldflags=-Wl,-z,max-page-size=16384" -o "$RUNNER_TEMP/awg-b/libobhodus_awg_lab.so" ./jni
cmp "$RUNNER_TEMP/awg-a/libobhodus_awg_lab.so" "$RUNNER_TEMP/awg-b/libobhodus_awg_lab.so"
cp "$RUNNER_TEMP/awg-a/libobhodus_awg_lab.so" "$RUNNER_TEMP/awg-build1.so"
echo AWG_ANDROID_NATIVE_REPRODUCIBILITY_PASS
"$ndk/llvm-readelf" --dyn-syms --wide "$RUNNER_TEMP/awg-build1.so" > "$RUNNER_TEMP/awg-symbols.txt"
for method in nativeStart nativeStartDirect nativeHandshakeMillis nativeDirectRunning nativeSent nativePort nativeReceived nativeStop; do grep -F "Java_org_olcbox_app_awglab_AwgAndroidNative_$method" "$RUNNER_TEMP/awg-symbols.txt";done
"$ndk/llvm-readelf" -lW "$RUNNER_TEMP/awg-build1.so" | tee "$RUNNER_TEMP/awg-loads.txt"
python3 - "$RUNNER_TEMP/awg-loads.txt" <<'PY'
import sys,pathlib
loads=[line.split() for line in pathlib.Path(sys.argv[1]).read_text().splitlines() if line.strip().startswith("LOAD")]
assert loads and all(int(row[-1],16)>=16384 for row in loads)
PY
sha256sum "$RUNNER_TEMP/awg-build1.so"
 | tee -a "$RUNNER_TEMP/awg-go-tests.txt"
ndk="$ANDROID_HOME/ndk/$ANDROID_NDK_VERSION/toolchains/llvm/prebuilt/linux-x86_64/bin"
export GOOS=android GOARCH=arm64 CGO_ENABLED=1 CC="$ndk/aarch64-linux-android24-clang"
mkdir -p "$RUNNER_TEMP/awg-a" "$RUNNER_TEMP/awg-b"
go build -trimpath -buildvcs=false -buildmode=c-shared -ldflags="-s -w -extldflags=-Wl,-z,max-page-size=16384" -o "$RUNNER_TEMP/awg-a/libobhodus_awg_lab.so" ./jni
go build -trimpath -buildvcs=false -buildmode=c-shared -ldflags="-s -w -extldflags=-Wl,-z,max-page-size=16384" -o "$RUNNER_TEMP/awg-b/libobhodus_awg_lab.so" ./jni
cmp "$RUNNER_TEMP/awg-a/libobhodus_awg_lab.so" "$RUNNER_TEMP/awg-b/libobhodus_awg_lab.so"
cp "$RUNNER_TEMP/awg-a/libobhodus_awg_lab.so" "$RUNNER_TEMP/awg-build1.so"
echo AWG_ANDROID_NATIVE_REPRODUCIBILITY_PASS
"$ndk/llvm-readelf" --dyn-syms --wide "$RUNNER_TEMP/awg-build1.so" > "$RUNNER_TEMP/awg-symbols.txt"
for method in nativeStart nativePort nativeReceived nativeStop; do grep -F "Java_org_olcbox_app_awglab_AwgAndroidNative_$method" "$RUNNER_TEMP/awg-symbols.txt";done
"$ndk/llvm-readelf" -lW "$RUNNER_TEMP/awg-build1.so" | tee "$RUNNER_TEMP/awg-loads.txt"
python3 - "$RUNNER_TEMP/awg-loads.txt" <<'PY'
import sys,pathlib
loads=[line.split() for line in pathlib.Path(sys.argv[1]).read_text().splitlines() if line.strip().startswith("LOAD")]
assert loads and all(int(row[-1],16)>=16384 for row in loads)
PY
sha256sum "$RUNNER_TEMP/awg-build1.so"
