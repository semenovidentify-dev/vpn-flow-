#!/bin/bash
# Passwordless diagnostic install; normal macOS Gatekeeper rules still apply.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
exec /bin/bash "$HERE/Install Home Flow.command" --finder-install
