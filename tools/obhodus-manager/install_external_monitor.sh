#!/usr/bin/env bash
# Run only on an independent Linux host. Never changes the monitored VPS.
set -Eeuo pipefail
umask 077
[[ $EUID -eq 0 ]] || { echo "Run as root"; exit 1; }
cd -- "$(dirname -- "$0")"
APP=/opt/obhodus-monitor
STATE=/var/lib/obhodus-monitor
[[ ! -e "$APP" && ! -e "$STATE" && ! -e /etc/systemd/system/obhodus-monitor.service && ! -e /etc/systemd/system/obhodus-monitor.timer ]] || { echo "Monitor already exists; use existing configuration"; exit 1; }
python3 -m py_compile telegram_alerts.py
install -d -m 0700 "$APP" "$STATE"
install -m 0600 telegram_alerts.py "$APP/telegram_alerts.py"
python3 "$APP/telegram_alerts.py" configure-external --state "$STATE"
cat > /etc/systemd/system/obhodus-monitor.service <<'UNIT'
[Unit]
Description=Obhodus independent TCP reachability monitor
After=network-online.target
Wants=network-online.target
[Service]
Type=oneshot
ExecStart=/usr/bin/python3 /opt/obhodus-monitor/telegram_alerts.py check-external --state /var/lib/obhodus-monitor
TimeoutStartSec=25
UMask=0077
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=strict
ProtectHome=yes
ReadWritePaths=/var/lib/obhodus-monitor
UNIT
cat > /etc/systemd/system/obhodus-monitor.timer <<'UNIT'
[Unit]
Description=Check Obhodus VPS externally every two minutes
[Timer]
OnBootSec=45s
OnUnitInactiveSec=2min
AccuracySec=10s
[Install]
WantedBy=timers.target
UNIT
systemctl daemon-reload
systemctl start obhodus-monitor.service
systemctl enable --now obhodus-monitor.timer
systemctl is-active --quiet obhodus-monitor.timer
echo "EXTERNAL MONITOR READY; TCP 443 only, not a tunnel test"
