#!/bin/bash
# HOME FLOW MANAGED LAUNCHER v1
set -euo pipefail
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
APP="$HOME/Applications/Home Flow.app"
URL="http://127.0.0.1:8766/"
if [ ! -x "$APP/Contents/MacOS/HomeFlow" ]; then
 printf 'Home Flow не установлен. Запусти установщик Home Flow.\n'; exit 1
fi
ready(){ curl --noproxy '*' -fsS --max-time 1 "$URL" 2>/dev/null | grep -F '<title>Home Flow' >/dev/null; }
if ready; then
 open -a 'Google Chrome' "$URL" || open "$URL"
 exit
fi
open "$APP"
for i in {1..30}; do if ready; then printf 'Home Flow запущен. Интерфейс откроется в Chrome.\n'; exit 0; fi; sleep .3; done
printf 'Home Flow не ответил. Журнал: %s\n' "$HOME/Library/Application Support/Home Flow/startup.log" >&2
exit 1
