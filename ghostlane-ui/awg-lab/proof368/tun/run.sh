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
adapter=vendor/github.com/amnezia-vpn/amneziawg-go/v3/tun/netstack
echo "a5c29a6d68b63012d012a2c978fbfff9e144407fb0a75215593f77781802fe82  $adapter/tun.go" | sha256sum -c
mkdir probe
cp "$proof/tun/probe.go" probe/main.go
echo 'standalone, regular' | tee "$out/cas.log"
go run -mod=vendor ./probe | tee -a "$out/cas.log"
echo 'standalone, race' | tee -a "$out/cas.log"
go run -mod=vendor -race ./probe | tee -a "$out/cas.log"
cp "$proof/tun/tun_test.go" .
gofmt -w proxy_test.go tun_test.go
cp "$src" original-gonet
cp "$adapter/tun.go" original-netstack
patch -d vendor/gvisor.dev/gvisor --batch --forward --fuzz=0 -p1 < "$proof/gonet-deadline.patch"
patch -d "$adapter" --batch --forward --fuzz=0 -p1 < "$proof/tun/ownership.patch"
echo "fdbed2acb005ffe67c24f5bf26b028f6dd28ba793d1c91726c172d13af40559d  $src" | sha256sum -c
echo "0d952616ca4075f4bc528d58a8155d4e7e84765eb8b48ba4df96fe3eac38cf89  $adapter/tun.go" | sha256sum -c
cp "$src" changed-gonet
cp "$adapter/tun.go" changed-netstack
for v in original timer buffers both; do
  cp original-gonet "$src"
  cp original-netstack "$adapter/tun.go"
  case $v in timer|both) cp changed-gonet "$src";; esac
  case $v in buffers|both) cp changed-netstack "$adapter/tun.go";; esac
  echo "$v" | tee -a "$out/versions" "$out/checks.log"
  sha256sum "$src" "$adapter/tun.go" proxy.go >> "$out/versions"
  GOMAXPROCS=4 go test -mod=vendor -race -v -count=2 -timeout 45s -run '^TestAdapter' . | tee -a "$out/checks.log"
  go test -mod=vendor -c -o "$v.test" .
  GOMAXPROCS=4 "./$v.test" -test.run '^TestAdapter' -test.v -test.timeout=45s | tee -a "$out/plain.log"
done
export GOMAXPROCS=1
cpu=$(python3 -c 'import os;print(min(os.sched_getaffinity(0)))')
echo "logical CPU $cpu, GOMAXPROCS=$GOMAXPROCS" >> "$out/versions"
order=('original timer both buffers' 'timer buffers original both' 'buffers both timer original' 'both original buffers timer')
for round in {1..8}; do
  for v in ${order[$(((round-1)%4))]}; do
    echo "BLOCK $round $v" | tee -a "$out/boundary.txt"
    taskset -c "$cpu" "./$v.test" -test.run='^$' -test.bench='^BenchmarkBoundary$' -test.timeout=45s -test.benchmem -test.benchtime=24000x | tee -a "$out/boundary.txt"
  done
done
python3 "$proof/tun/report.py" "$out/boundary.txt" | tee "$out/summary.txt"
