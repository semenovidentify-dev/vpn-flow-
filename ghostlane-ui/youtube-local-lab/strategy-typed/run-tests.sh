#!/bin/sh
set -eu
cd "$(dirname "$0")"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT INT TERM
base=../strategy-stage2
[ -d "$base" ] || base=../strategy
kotlinc "$base"/YoutubeExternalStrategySource.kt "$base"/YoutubeExternalProbePlan.kt "$base"/YoutubeExternalStore.kt "$base"/YoutubeExternalStoreCodec.kt "$base"/YoutubeExternalAtomicFile.kt YoutubeTypedProgram.kt YoutubeTypedStrategySource.kt YoutubeTypedProbePlan.kt YoutubeTypedStore.kt YoutubeTypedStoreCodec.kt YoutubeTypedProgramTest.kt YoutubeTypedStoreTest.kt -include-runtime -d "$tmp/stage4-test.jar"
java -jar "$tmp/stage4-test.jar" "$@"
