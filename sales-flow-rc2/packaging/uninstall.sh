#!/usr/bin/env bash
# Stops and removes the previous version. Settings, Telegram session and history are KEPT in
# ~/Library/Application Support/SalesFlow (delete that folder yourself for a full reset).
launchctl bootout "gui/$(id -u)/app.salesflow.daemon" 2>/dev/null
rm -f "$HOME/Library/LaunchAgents/app.salesflow.daemon.plist"
pkill -f "Sales Flow.app" 2>/dev/null
rm -rf "/Applications/Sales Flow.app"
echo "Готово. Настройки сохранены."
