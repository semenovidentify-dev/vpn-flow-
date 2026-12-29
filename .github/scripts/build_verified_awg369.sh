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
# Both owner-approved local patches are applied only to the verified vendored
# sources. Never modify the Go module cache or silently patch another upstream.
test "$(go list -m -f '{{.Version}} {{.Sum}}' gvisor.dev/gvisor)" = "v0.0.0-20231202080848-1f7806d17489 h1:ze1vwAdliUAr68RQ5NtufWaXaOg8WUO2OACzEV+TNdE="
test "$version" = "v3.1.20260814"
go mod vendor
patchdir=../home368
echo "ca2b992011a8b1a56620833d3195b306a82794a974fe4b35b93c718bec69e792  $patchdir/gonet-deadline.patch" | sha256sum -c
echo "147e0b310c7a0629eeaa6387dc5e6d1c954072da295c2214b1c64fa57af35d83  $patchdir/ownership.patch" | sha256sum -c
gonet=vendor/gvisor.dev/gvisor/pkg/tcpip/adapters/gonet/gonet.go
adapter=vendor/github.com/amnezia-vpn/amneziawg-go/v3/tun/netstack
echo "a87fb7e618ec493b090e789a0b254a800fd57050250902012684b5d9e58fcf58  $gonet" | sha256sum -c
echo "a5c29a6d68b63012d012a2c978fbfff9e144407fb0a75215593f77781802fe82  $adapter/tun.go" | sha256sum -c
patch -d vendor/gvisor.dev/gvisor --batch --forward --fuzz=0 -p1 < "$patchdir/gonet-deadline.patch"
patch -d "$adapter" --batch --forward --fuzz=0 -p1 < "$patchdir/ownership.patch"
echo "fdbed2acb005ffe67c24f5bf26b028f6dd28ba793d1c91726c172d13af40559d  $gonet" | sha256sum -c
echo "0d952616ca4075f4bc528d58a8155d4e7e84765eb8b48ba4df96fe3eac38cf89  $adapter/tun.go" | sha256sum -c
echo AWG_368_EXACT_VENDOR_PATCHES_APPLIED
cp "$patchdir/deadline_test.go" "$(dirname "$gonet")/obhodus_deadline368_test.go"
VARIANT=reuse go test -mod=vendor -v -count=1 -timeout 120s -run '^TestProof' gvisor.dev/gvisor/pkg/tcpip/adapters/gonet | tee "$RUNNER_TEMP/awg-deadline368-tests.txt"
VARIANT=reuse go test -mod=vendor -race -count=1 -timeout 120s -run '^TestProof' gvisor.dev/gvisor/pkg/tcpip/adapters/gonet | tee -a "$RUNNER_TEMP/awg-deadline368-tests.txt"
go test -mod=vendor -v -count=1 -timeout 120s ./... | tee "$RUNNER_TEMP/awg-go-tests.txt"
grep -F -- '--- PASS: TestPinnedAWGNetstackTCPUDP' "$RUNNER_TEMP/awg-go-tests.txt"
grep -F -- '--- PASS: TestProtectionGate' "$RUNNER_TEMP/awg-go-tests.txt"
grep -F -- '--- PASS: TestRoutingMatrix' "$RUNNER_TEMP/awg-go-tests.txt"
grep -F -- '--- PASS: TestDirectAWGHandshakeAndPayloadFixture' "$RUNNER_TEMP/awg-go-tests.txt"
grep -F -- '--- PASS: TestDirectAWGEncryptedMultiFlowReconnect' "$RUNNER_TEMP/awg-go-tests.txt"
grep -F -- '--- PASS: TestDirectAWGDualStackPayloadFixture' "$RUNNER_TEMP/awg-go-tests.txt"
go test -mod=vendor -race -count=1 -timeout 120s -run 'TestDirect|TestUDPResponseFrame|TestIndependentUDPResponseFrames|TestUDPDatagramParseLegacyParity|TestUDPSenderAuthorizationParity|TestUDPFlowCacheLegacyAliasAndCapacity|TestUDPDomainOwnedOnMiss|TestExistingUDPFlowNoAllocations|TestPinnedAWGNetstackTCPUDP|TestRuntimeMetrics367' ./... | tee -a "$RUNNER_TEMP/awg-go-tests.txt"
go test -mod=vendor -bench 'BenchmarkUDP(ResponseFraming|DatagramExistingFlow)' -benchmem -run '^$' ./... | tee -a "$RUNNER_TEMP/awg-go-tests.txt"
# 36.0.9 must prove send-only flows survive retirement horizon and stop closes
# the registered endpoints. This is the actual encrypted local flow, both
# ordinary and race; no synthetic device battery/performance claim.
grep -F -- '--- PASS: TestUDP369StopRegisteredWrite' "$RUNNER_TEMP/awg-go-tests.txt"
grep -F -- '--- PASS: TestUDP369RejectLateDial' "$RUNNER_TEMP/awg-go-tests.txt"
grep -F -- '--- PASS: TestUDP369IdleState' "$RUNNER_TEMP/awg-go-tests.txt"
go test -mod=vendor -race -v -count=1 -timeout 120s -run 'TestUDP369(Stop|Reject|IdleState)' ./... | tee -a "$RUNNER_TEMP/awg-go-tests.txt"
OBHODUS_369_LONG=1 go test -mod=vendor -v -count=1 -timeout 150s -run '^TestUDP369EncryptedSendOnly$' . | tee -a "$RUNNER_TEMP/awg-go-tests.txt"
OBHODUS_369_LONG=1 go test -mod=vendor -race -v -count=1 -timeout 150s -run '^TestUDP369EncryptedSendOnly$' . | tee -a "$RUNNER_TEMP/awg-go-tests.txt"
ndk="$ANDROID_HOME/ndk/$ANDROID_NDK_VERSION/toolchains/llvm/prebuilt/linux-x86_64/bin"
export GOOS=android GOARCH=arm64 CGO_ENABLED=1 CC="$ndk/aarch64-linux-android24-clang"
mkdir -p "$RUNNER_TEMP/awg-a" "$RUNNER_TEMP/awg-b"
go build -mod=vendor -trimpath -buildvcs=false -buildmode=c-shared -ldflags="-s -w -extldflags=-Wl,-z,max-page-size=16384" -o "$RUNNER_TEMP/awg-a/libobhodus_awg_lab.so" ./jni
go build -mod=vendor -trimpath -buildvcs=false -buildmode=c-shared -ldflags="-s -w -extldflags=-Wl,-z,max-page-size=16384" -o "$RUNNER_TEMP/awg-b/libobhodus_awg_lab.so" ./jni
cmp "$RUNNER_TEMP/awg-a/libobhodus_awg_lab.so" "$RUNNER_TEMP/awg-b/libobhodus_awg_lab.so"
cp "$RUNNER_TEMP/awg-a/libobhodus_awg_lab.so" "$RUNNER_TEMP/awg-build1.so"
echo AWG_ANDROID_NATIVE_REPRODUCIBILITY_PASS
"$ndk/llvm-readelf" --dyn-syms --wide "$RUNNER_TEMP/awg-build1.so" > "$RUNNER_TEMP/awg-symbols.txt"
for method in nativeStart nativeStartDirect nativeHandshakeMillis nativeDirectRunning nativeSent nativeRuntimeMetrics367 nativePort nativeReceived nativeStop; do grep -F "Java_org_olcbox_app_awglab_AwgAndroidNative_$method" "$RUNNER_TEMP/awg-symbols.txt";done
"$ndk/llvm-readelf" -lW "$RUNNER_TEMP/awg-build1.so" | tee "$RUNNER_TEMP/awg-loads.txt"
python3 - "$RUNNER_TEMP/awg-loads.txt" <<'PY'
import sys,pathlib
loads=[line.split() for line in pathlib.Path(sys.argv[1]).read_text().splitlines() if line.strip().startswith("LOAD")]
assert loads and all(int(row[-1],16)>=16384 for row in loads)
PY
sha256sum "$RUNNER_TEMP/awg-build1.so"
