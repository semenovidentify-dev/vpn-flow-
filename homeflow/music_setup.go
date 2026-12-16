package main

import (
	"context"
	"errors"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"time"
)

// Local UI only. Neither paths nor URL arguments are supplied by the caller.
func musicSetup(ctx context.Context, state, action string) object {
	if runtime.GOOS != "darwin" {
		return failure(errors.New("Подключение расширения доступно на Mac"))
	}
	ctx, cancel := context.WithTimeout(ctx, 4*time.Second)
	defer cancel()
	switch action {
	case "extension_folder":
		dir := filepath.Join(state, "MusicFlow Chrome 0.21.13")
		actual, e := filepath.EvalSymlinks(dir)
		if e != nil || actual != dir {
			return failure(errors.New("Нужна установленная папка расширения MusicFlow"))
		}
		fi, e := os.Lstat(filepath.Join(dir, "manifest.json"))
		if e != nil || !fi.Mode().IsRegular() {
			return failure(errors.New("Расширение не найдено. Повтори установку Home Flow"))
		}
		if exec.CommandContext(ctx, "/usr/bin/open", "-R", dir).Run() != nil {
			return failure(errors.New("Не удалось открыть Finder"))
		}
	case "extension_page":
		if exec.CommandContext(ctx, "/usr/bin/open", "-a", "Google Chrome", "chrome://extensions/").Run() != nil {
			return failure(errors.New("Введи chrome://extensions/ в адресной строке Chrome"))
		}
	default:
		return failure(errors.New("Неизвестный шаг подключения"))
	}
	return ok(object{"status": "open_accepted"})
}
