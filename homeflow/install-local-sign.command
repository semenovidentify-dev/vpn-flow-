#!/bin/bash
# Explicit opt-in local signing in a dedicated Home Flow keychain.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
exec /bin/bash "$HERE/Install Home Flow.command" --local-sign
