#!/usr/bin/env bash
# Source-only Linux harness. All writes below are in a fresh directory.
set -euo pipefail
proof="$(cd "$(dirname "$0")" && pwd)"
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
cp "$src" original
cp "$proof/deadline_test.go" "vendor/$path/proof_test.go"
gofmt -w proxy_test.go "vendor/$path/proof_test.go"
cp proxy_test.go "$out/proxy_test.go"
cp "vendor/$path/proof_test.go" "$out/deadline_test.go"
for v in original reuse; do
  export VARIANT="$v"
  if [[ $v == reuse ]]; then
    python3 "$proof/variant.py" "$src"
    echo "fdbed2acb005ffe67c24f5bf26b028f6dd28ba793d1c91726c172d13af40559d  $src" | sha256sum -c
  fi
  cp "$src" "$v.src"
  sha256sum "$src" proxy.go >> "$out/versions"
  go test -mod=vendor -c -o "$v.test" .
  go test -mod=vendor -v -count=1 -timeout 45s -run '^TestProof' "$path" | tee "$out/$v.timer.log"
  ./"$v.test" -test.v -test.timeout=45s -test.run '^TestProof(HOL|CancelDial|AuthCap|Socket|Lifecycle)$' | tee "$out/$v.proxy.log"
done
# Parallelize only independent correctness tests. Measurements are serial.
./original.test -test.v -test.run '^TestProofSendOnly$' -test.timeout 48s > "$out/original.oneway.log" 2>&1 &
pa=$!
./reuse.test -test.v -test.run '^TestProofSendOnly$' -test.timeout 48s > "$out/reuse.oneway.log" 2>&1 &
pb=$!
for v in original reuse; do
  export VARIANT="$v"
  cp "$v.src" "$src"
  go test -mod=vendor -race -v -count=2 -timeout 90s -run '^TestProof(Semantics|CallbackAlreadyRunning|ReplacedChannel|Contended|Quiescence|HOL|CancelDial|AuthCap|Socket|Lifecycle)$' "$path" . | tee "$out/$v.race.log"
done
rc=0
wait "$pa" || rc=1
wait "$pb" || rc=1
cat "$out/"*.oneway.log
test "$rc" = 0

export GOMAXPROCS=1
cpu=$(python3 -c 'import os;print(min(os.sched_getaffinity(0)))')
echo "logical CPU $cpu, GOMAXPROCS=$GOMAXPROCS" >> "$out/versions"
run() {
  local name="$1" v="$2" n="$3"
  taskset -c "$cpu" "./$v.test" -test.run='^$' -test.timeout=75s -test.bench="^Benchmark$name$" -test.benchmem -test.benchtime="${n}x"
}
for v in original reuse; do run UDP "$v" 1024 >/dev/null; run Deadline "$v" 10000 >/dev/null; done
for round in {1..10}; do
  if (( round % 2 )); then order='original reuse'; else order='reuse original'; fi
  for v in $order; do
    echo "PAIR $round $v" | tee -a "$out/paired.txt"
    run Deadline "$v" 600000 | tee -a "$out/paired.txt"
    run UDP "$v" 24000 | tee -a "$out/paired.txt"
  done
done
# Profiles are sampled in separate processes after the last measured pair.
for v in original reuse; do
  taskset -c "$cpu" "./$v.test" -test.run='^$' -test.bench='^BenchmarkUDP$' -test.benchtime=85000x -test.cpuprofile=cpu.prof -test.memprofile=mem.prof
  for mode in cpu alloc_space alloc_objects; do
    prof=mem.prof
    flag="-$mode"
    if [[ $mode == cpu ]];then prof=cpu.prof;flag='';fi
    go tool pprof -top -nodecount=50 $flag "./$v.test" "$prof" > "$out/$v.$mode.txt"
  done
done
python3 "$proof/analyze.py" "$out/paired.txt" | tee "$out/summary.txt"
