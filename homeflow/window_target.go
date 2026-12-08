package main

import (
	"context"
	"encoding/json"
	"errors"
	"sort"
	"unicode"
)

// Resolve exact application names, optional aliases and bundle identifiers.
// Names are data, never executable code or arbitrary paths.
func windowTargetNames(query string) ([]string, error) {
	if !appQuery(query) {
		return nil, errAppNotFound
	}
	for _, r := range query {
		if unicode.IsControl(r) || unicode.In(r, unicode.Cf, unicode.Zl, unicode.Zp) {
			return nil, errAppNotFound
		}
	}
	names := appNames(query)
	out := make([]string, 0, len(names))
	for name := range names {
		out = append(out, name)
	}
	sort.Strings(out)
	return out, nil
}

// Serialize this native action, not the whole HTTP server. Cancelled callers
// must never enter a native operation after waiting for a previous one.
type windowActionGate chan struct{}

func (g windowActionGate) run(ctx context.Context, raw string, action func(context.Context, string) int) int {
	if ctx.Err() != nil {
		return 8
	}
	select {
	case <-ctx.Done():
		return 8
	case g <- struct{}{}:
		defer func() { <-g }()
	}
	if ctx.Err() != nil {
		return 8
	}
	return action(ctx, raw)
}

var nativeWindowGate = make(windowActionGate, 1)

func minimizeRunningWindow(ctx context.Context, query string) object {
	return runNativeWindowAction(ctx, query, "minimize")
}

func windowActionSpec(action string) (int, string, bool) {
	switch action {
	case "minimize":
		return 0, "minimized", true
	case "restore":
		return 1, "visible", true
	case "fullscreen":
		return 2, "fullscreen_changed", true
	case "unfullscreen":
		return 3, "fullscreen_changed", true
	case "center":
		return 4, "window_centered", true
	case "tile_left":
		return 5, "window_placed", true
	case "tile_right":
		return 6, "window_placed", true
	case "fill":
		return 7, "window_placed", true
	default:
		return 0, "", false
	}
}

func runNativeWindowAction(ctx context.Context, query, action string) object {
	operation, confirmed, supported := windowActionSpec(action)
	if !supported {
		return failure(errors.New("Неподдерживаемая операция с окном"))
	}
	names, err := windowTargetNames(query)
	if err != nil {
		return failure(err)
	}
	if err = ctx.Err(); err != nil {
		return failure(err)
	}
	raw, err := json.Marshal(names)
	if err != nil {
		return failure(err)
	}
	status := nativeWindowGate.run(ctx, string(raw), func(c context.Context, names string) int {
		return nativeSetMatchingWindow(c, names, operation)
	})
	return windowActionResult(query, confirmed, status)
}

func windowActionResult(query, confirmed string, status int) object {
	switch status {
	case 0:
		return ok(object{"app": query, "status": confirmed})
	case 1:
		return failure(errors.New("Универсальный доступ не подтверждён для текущего Home Flow"))
	case 2:
		return failure(errors.New("Запущенное приложение не найдено"))
	case 3:
		return failure(errors.New("Несколько подходящих приложений; уточни название"))
	case 4:
		return failure(errors.New("Доступное окно не найдено"))
	case 5:
		return failure(errors.New("Несколько окон без однозначной цели; выбери нужное окно"))
	case 6:
		return failure(errors.New("Изменение состояния окна не подтверждено"))
	case 8:
		return failure(errors.New("Команда отменена до изменения окна"))
	case 9:
		return object{"ok": false, "status": "window_change_unconfirmed", "error": "Окно могло частично изменить положение или размер; итог не подтверждён. Проверь окно перед повторной командой."}
	default:
		return failure(errors.New("Нативное управление окнами недоступно"))
	}
}
