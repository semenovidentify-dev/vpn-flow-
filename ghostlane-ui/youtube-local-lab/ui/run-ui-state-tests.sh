#!/bin/sh
set -eu
cd "$(dirname "$0")"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT INT TERM
kotlinc YoutubeExperimentUiState353.kt YoutubeExperimentUiStateTest353.kt -include-runtime -d "$tmp/ui-state-test.jar"
java -jar "$tmp/ui-state-test.jar"
