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
	status := nativeMinimizeMatchingWindow(string(raw))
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
	default:
		return failure(errors.New("Нативное управление окнами недоступно"))
	}
}
