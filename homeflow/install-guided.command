#!/bin/bash
# Double-click entry point. The worker survives closing the Terminal window.
set -eu
umask 077
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
HERE="$(cd "$(dirname "$0")" && pwd)"
STATE="$HOME/Library/Application Support/Home Flow"
LOGS="$STATE/InstallLogs"
[ "$(uname -s)" = Darwin ] && [ "$(uname -m)" = arm64 ] || { echo "Требуется Mac с Apple Silicon."; exit 1; }
[ ! -L "$STATE" ] && [ ! -L "$LOGS" ] || { echo "Неожиданная ссылка в папке Home Flow."; exit 1; }
mkdir -p "$LOGS"
chmod 700 "$LOGS"
LOG="$(mktemp "$LOGS/install.XXXXXX")"
echo "Home Flow 24.1 — установка проверенной сборки."
echo "Если появится системное окно открытия приложения, подтверди его обычным способом."
echo "Установка продолжится даже после закрытия Терминала; результат: $STATE/last-install-status.txt"
echo "Журнал: $LOG"
/usr/bin/nohup /bin/bash "$HERE/Install Home Flow.command" --guided-install > "$LOG" 2>&1 < /dev/null &
WORKER=$!
RC=0
wait "$WORKER" || RC=$?
cat "$LOG"
exit "$RC"
