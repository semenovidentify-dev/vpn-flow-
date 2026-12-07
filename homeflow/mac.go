package main

import (
	"context"
	"errors"
	"os/exec"
	"runtime"
	"strings"
)

// Only fixed app names; no arbitrary commands, arguments, or paths.
var macApps = map[string][]string{"telegram": {"Telegram", "Telegram Desktop"}, "chrome": {"Google Chrome"}, "safari": {"Safari"}, "finder": {"Finder"}, "notes": {"Notes"}, "calendar": {"Calendar"}, "calculator": {"Calculator"}, "terminal": {"Terminal"}, "settings": {"System Settings"}, "photoshop": {"Adobe Photoshop 2026", "Adobe Photoshop 2025", "Adobe Photoshop"}, "figma": {"Figma"}, "chatgpt": {"ChatGPT", "ChatGPT Classic"}}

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

// Use a single native Accessibility operation for any uniquely identified
// running application, not the legacy list of launch aliases.
func minimizeMac(ctx context.Context, name string) object {
	return minimizeRunningWindow(ctx, name)
}
