package main

import (
	"context"
	"errors"
	"os/exec"
	"runtime"
	"strings"
)

// Only fixed app names; no arbitrary commands, arguments, or paths.
var macApps = map[string][]string{"telegram": {"Telegram", "Telegram Desktop"}, "chrome": {"Google Chrome"}, "safari": {"Safari"}, "finder": {"Finder"}, "notes": {"Notes"}, "calendar": {"Calendar"}, "calculator": {"Calculator"}, "settings": {"System Settings"}, "photoshop": {"Adobe Photoshop 2026", "Adobe Photoshop 2025", "Adobe Photoshop"}, "figma": {"Figma"}, "chatgpt": {"ChatGPT"}}

func launchMac(ctx context.Context, name string, run func(context.Context, string) error) object {
	apps := macApps[strings.ToLower(strings.TrimSpace(name))]
	if len(apps) == 0 {
		return failure(errors.New("Это приложение ещё не добавлено"))
	}
	for _, a := range apps {
		if run(ctx, a) == nil {
			return ok(object{"app": a, "status": "launch_accepted"})
		}
		if ctx.Err() != nil {
			break
		}
	}
	return failure(errors.New("Не удалось открыть приложение; проверь, установлено ли оно"))
}
func openMac(ctx context.Context, a string) error {
	if runtime.GOOS != "darwin" {
		return errors.New("Требуется macOS")
	}
	return exec.CommandContext(ctx, "/usr/bin/open", "-a", a).Run()
}

// Only the named app's front window; no arbitrary script or keystrokes.
func minimizeMac(ctx context.Context, name string) object {
	if runtime.GOOS != "darwin" {
		return failure(errors.New("Требуется macOS"))
	}
	apps := macApps[strings.ToLower(strings.TrimSpace(name))]
	if len(apps) == 0 {
		return failure(errors.New("Уточни приложение из разрешённого списка"))
	}
	script := `on run argv
set appName to item 1 of argv
tell application "System Events"
if not (exists application process appName) then return "not_running"
tell application process appName
if (count of windows) is 0 then return "no_window"
set value of attribute "AXMinimized" of window 1 to true
if value of attribute "AXMinimized" of window 1 is true then return "minimized"
return "unconfirmed"
end tell
end tell
end run`
	for _, app := range apps {
		b, e := exec.CommandContext(ctx, "/usr/bin/osascript", "-e", script, app).Output()
		if e != nil {
			return failure(errors.New("Не удалось свернуть окно. Проверь разрешения Автоматизация и Универсальный доступ macOS"))
		}
		switch strings.TrimSpace(string(b)) {
		case "minimized":
			return ok(object{"app": app, "status": "minimized"})
		case "not_running", "no_window":
			continue
		default:
			return failure(errors.New("Сворачивание не подтверждено"))
		}
	}
	return failure(errors.New("Открытое окно приложения не найдено"))
}
