#!/bin/sh
set -eu
cd "$(dirname "$0")"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT INT TERM
kotlinc YoutubeExternalStrategySource.kt YoutubeExternalProbePlan.kt YoutubeExternalStore.kt YoutubeExternalStoreCodec.kt YoutubeExternalAtomicFile.kt YoutubeExternalStoreTest.kt -include-runtime -d "$tmp/store-test.jar"
java -jar "$tmp/store-test.jar"
