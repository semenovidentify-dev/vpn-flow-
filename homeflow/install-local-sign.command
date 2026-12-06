#!/bin/bash
# Explicit opt-in local signing on the owner's Mac. Private key stays
# in Keychain. No certificate creation, export or trust changes.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
exec /bin/bash "$HERE/Install Home Flow.command" --local-sign
