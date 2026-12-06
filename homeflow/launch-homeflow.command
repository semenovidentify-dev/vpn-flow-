#!/bin/bash
# HOME FLOW MANAGED LAUNCHER v1
set -euo pipefail
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
APP="$HOME/Applications/Home Flow.app"
if [ ! -x "$APP/Contents/MacOS/HomeFlow" ]; then
 printf 'Home Flow не установлен.\n'; exit 1
fi
# The new native AppKit host handles both launch and reopen.
open "$APP"
