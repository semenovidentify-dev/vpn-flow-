#!/bin/sh
set -eu
cd "$(dirname "$0")"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT INT TERM
kotlinc YoutubeStrategyPack.kt YoutubeStrategyRegistry.kt YoutubeStrategySnapshotCodec.kt YoutubeStrategyTest.kt YoutubeExternalStrategySource.kt YoutubeExternalGitHubRest.kt YoutubeExternalProbePlan.kt YoutubeExternalStrategyTest.kt -include-runtime -d "$tmp/strategy-test.jar"
java -jar "$tmp/strategy-test.jar" "$@"
