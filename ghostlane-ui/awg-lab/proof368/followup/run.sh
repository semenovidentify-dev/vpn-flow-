#!/usr/bin/env bash
# Source-only Linux harness. All writes below are in a fresh directory.
set -euo pipefail
proof="$(cd "$(dirname "$0")/.." && pwd)"
out="$(realpath -m "${1:?pass an empty results directory}")"
mkdir -p "$out"
test -z "$(ls -A "$out")"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cd "$tmp"
cp "$proof"/../go/{go.mod,go.sum,proxy.go} .
cp "$proof/proxy_test.go" .
export CGO_ENABLED=1 GOTOOLCHAIN=local GOWORK=off GOFLAGS='' GOPROXY=https://proxy.golang.org GOSUMDB=sum.golang.org
echo '38293a695d74cff4738342ef27f5eb1d42aebd751a11132e9f3a9354c3111e84  proxy.go' | sha256sum -c
go version | tee "$out/versions"
grep -q 'go1.25.0 ' "$out/versions"
go mod tidy
go mod verify
go list -m -f '{{.Path}} {{.Version}} {{.Sum}}' gvisor.dev/gvisor github.com/amnezia-vpn/amneziawg-go/v3 | tee -a "$out/versions"
grep -Fx 'gvisor.dev/gvisor v0.0.0-20231202080848-1f7806d17489 h1:ze1vwAdliUAr68RQ5NtufWaXaOg8WUO2OACzEV+TNdE=' "$out/versions"
grep -Fx 'github.com/amnezia-vpn/amneziawg-go/v3 v3.1.20260814 h1:l2AhBD+sFycU8Im81n/bZORMxW7fWtlZJEuJ4Hh0+z0=' "$out/versions"
go mod vendor
path=gvisor.dev/gvisor/pkg/tcpip/adapters/gonet
src=vendor/$path/gonet.go
echo "a87fb7e618ec493b090e789a0b254a800fd57050250902012684b5d9e58fcf58  $src" | sha256sum -c
# Apply to the private vendored copy only. Exact postimage must match A/B.
cp "$proof/followup/scopes_test.go" .
patch -d vendor/gvisor.dev/gvisor --batch --forward --fuzz=0 -p1 < "$proof/gonet-deadline.patch"
echo "fdbed2acb005ffe67c24f5bf26b028f6dd28ba793d1c91726c172d13af40559d  $src" | sha256sum -c
sha256sum "$src" proxy.go >> "$out/versions"
gofmt -w proxy_test.go scopes_test.go
go test -mod=vendor -c -o scopes.test .
export GOMAXPROCS=1
cpu=$(python3 -c 'import os;print(min(os.sched_getaffinity(0)))')
echo "logical CPU $cpu, GOMAXPROCS=$GOMAXPROCS" >> "$out/versions"
taskset -c "$cpu" ./scopes.test -test.run='^Test(StopDuringWrite|QuietAssociation)$' -test.v -test.timeout=70s | tee "$out/idle-stop.log"
for round in {1..6}; do
  if (( round % 2 )); then order='UDP OSLoop StackOnly'; else order='StackOnly OSLoop UDP'; fi
  echo "GROUP $round" | tee -a "$out/controls.txt"
  for name in $order; do
    taskset -c "$cpu" ./scopes.test -test.run='^$' -test.bench="^Benchmark$name$" -test.timeout=45s -test.benchmem -test.benchtime=30000x | tee -a "$out/controls.txt"
  done
done
