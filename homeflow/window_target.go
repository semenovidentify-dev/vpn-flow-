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

var minimizeWindowGate = make(windowActionGate, 1)

func minimizeRunningWindow(ctx context.Context, query string) object {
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
	status := minimizeWindowGate.run(ctx, string(raw), nativeMinimizeMatchingWindow)
	switch status {
	case 0:
		return ok(object{"app": query, "status": "minimized"})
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
		return failure(errors.New("Сворачивание окна не подтверждено"))
	case 8:
		return failure(errors.New("Команда отменена до изменения окна"))
	default:
		return failure(errors.New("Нативное управление окнами недоступно"))
	}
}
