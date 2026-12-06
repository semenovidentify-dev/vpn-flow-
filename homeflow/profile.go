package main

import (
	"encoding/json"
	"errors"
	"os"
	"path/filepath"
	"strings"
	"unicode/utf8"
)

type userProfile struct {
	Name  string `json:"name"`
	Style string `json:"style"`
}

func (m *memoryStore) profile(action, field, value string) object {
	m.mu.Lock()
	defer m.mu.Unlock()
	path := filepath.Join(filepath.Dir(m.path), "profile.json")
	var p userProfile
	b, e := os.ReadFile(path)
	if e == nil {
		if len(b) > 8192 || json.Unmarshal(b, &p) != nil {
			return failure(errors.New("Профиль повреждён; не перезаписываю"))
		}
	} else if !os.IsNotExist(e) {
		return failure(errors.New("Профиль недоступен"))
	}
	if action == "get" {
		return ok(object{"profile": p})
	}
	if action != "set" {
		return failure(errors.New("Неизвестное действие"))
	}
	value = strings.TrimSpace(value)
	switch field {
	case "name":
		if utf8.RuneCountInString(value) > 80 {
			return failure(errors.New("Имя слишком длинное"))
		}
		p.Name = value
	case "style":
		if utf8.RuneCountInString(value) > 500 {
			return failure(errors.New("Предпочтение слишком длинное"))
		}
		p.Style = value
	default:
		return failure(errors.New("Неизвестное поле профиля"))
	}
	if e = os.MkdirAll(filepath.Dir(path), 0700); e != nil {
		return failure(e)
	}
	b, e = json.MarshalIndent(p, "", "  ")
	if e != nil {
		return failure(e)
	}
	f, e := os.CreateTemp(filepath.Dir(path), ".profile-*")
	if e != nil {
		return failure(e)
	}
	defer os.Remove(f.Name())
	if _, e = f.Write(b); e != nil {
		f.Close()
		return failure(e)
	}
	if e = f.Close(); e != nil {
		return failure(e)
	}
	if e = os.Rename(f.Name(), path); e != nil {
		return failure(e)
	}
	return ok(object{"profile": p, "saved": true})
}
