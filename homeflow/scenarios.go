package main

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"sync"
	"unicode/utf8"
)

type scenarioStep struct {
	Tool string            `json:"tool"`
	Args map[string]string `json:"args"`
}
type scenario struct {
	Name    string         `json:"name"`
	Trigger string         `json:"trigger,omitempty"`
	Steps   []scenarioStep `json:"steps"`
}
type scenarioStore struct {
	path  string
	mu    sync.Mutex
	runMu sync.Mutex
}

func defaultScenarios(m *memoryStore) *scenarioStore {
	return &scenarioStore{path: filepath.Join(filepath.Dir(m.path), "scenarios.json")}
}
func (s *scenarioStore) load() ([]scenario, error) {
	b, e := os.ReadFile(s.path)
	if os.IsNotExist(e) {
		return []scenario{}, nil
	}
	if e != nil {
		return nil, e
	}
	if len(b) > 256<<10 {
		return nil, errors.New("Файл сценариев слишком велик")
	}
	var a []scenario
	if json.Unmarshal(b, &a) != nil {
		return nil, errors.New("Файл сценариев повреждён; не перезаписываю")
	}
	return a, nil
}
func (s *scenarioStore) save(a []scenario) error {
	b, e := json.MarshalIndent(a, "", "  ")
	if e != nil {
		return e
	}
	if e = os.MkdirAll(filepath.Dir(s.path), 0700); e != nil {
		return e
	}
	f, e := os.CreateTemp(filepath.Dir(s.path), ".scenarios-")
	if e != nil {
		return e
	}
	defer os.Remove(f.Name())
	_, e = f.Write(b)
	ce := f.Close()
	if e != nil {
		return e
	}
	if ce != nil {
		return ce
	}
	return os.Rename(f.Name(), s.path)
}
// Normalize the old direct voice tool names without accepting extra arguments.
func canonicalStep(st scenarioStep) scenarioStep {
 if len(st.Args)==0 {
  switch st.Tool {
  case "display_on": return scenarioStep{Tool:"display",Args:map[string]string{"action":"on"}}
  case "display_off": return scenarioStep{Tool:"display",Args:map[string]string{"action":"off"}}
  }
 }
 return st
}
func validStep(st scenarioStep) bool {
 st=canonicalStep(st)
 a := st.Args
	allowed := map[string]bool{}
	switch st.Tool {
	case "display":
		allowed["action"] = true
		if a["action"] != "on" && a["action"] != "off" {
			return false
		}
	case "music":
		allowed["action"] = true
		allowed["value"] = true
		switch a["action"] {
		case "play", "pause":
			if a["value"] != "" {
				return false
			}
		case "play_track", "play_artist":
   if strings.TrimSpace(a["value"])=="" || utf8.RuneCountInString(a["value"])>180 { return false }
  case "volume":
   v, e := strconv.Atoi(a["value"])
			if e != nil || v < 0 || v > 100 {
				return false
			}
		default:
			return false
		}
	case "smart_home":
		allowed["action"] = true
		allowed["target"] = true
		if (a["action"] != "on" && a["action"] != "off") || strings.TrimSpace(a["target"]) == "" || utf8.RuneCountInString(a["target"]) > 120 {
			return false
		}
	case "open_app", "minimize_app", "close_app":
  allowed["app"] = true
  if st.Tool=="close_app" && (a["app"]=="chrome" || a["app"]=="finder") { return false }
		if len(macApps[a["app"]]) == 0 {
			return false
		}
	default:
		return false
	}
	for k := range a {
		if !allowed[k] {
			return false
		}
	}
	return true
}
func validateScenario(sc scenario) bool {
	if strings.TrimSpace(sc.Name) == "" || utf8.RuneCountInString(sc.Name) > 80 || utf8.RuneCountInString(sc.Trigger) > 100 || len(sc.Steps) < 1 || len(sc.Steps) > 6 {
		return false
	}
	for _, st := range sc.Steps {
		if !validStep(st) {
			return false
		}
	}
	return true
}
func (s *scenarioStore) command(ctx context.Context, a map[string]string, run func(context.Context, scenarioStep) object) object {
	action := a["action"]
	name := strings.TrimSpace(a["name"])
	key := normalized(name)
	if action == "run" {
		s.runMu.Lock()
		defer s.runMu.Unlock()
	}
	s.mu.Lock()
	all, e := s.load()
	if e != nil {
		s.mu.Unlock()
		return failure(e)
	}
	if action == "list" {
		s.mu.Unlock()
		return ok(object{"scenarios": all})
	}
	if key == "" {
		s.mu.Unlock()
		return failure(errors.New("Укажи название сценария"))
	}
	idx := -1
	for i, sc := range all {
		if normalized(sc.Name) == key || (sc.Trigger != "" && normalized(sc.Trigger) == key) {
			idx = i
			break
		}
	}
	switch action {
	case "create", "update":
		sc := scenario{Name: name, Trigger: strings.TrimSpace(a["trigger"])}
		if len(a["steps"]) > 4096 {
			s.mu.Unlock()
			return failure(errors.New("Слишком длинный сценарий"))
		}
		d := json.NewDecoder(strings.NewReader(a["steps"]))
		d.DisallowUnknownFields()
		var extra any
		if d.Decode(&sc.Steps) != nil || d.Decode(&extra) != io.EOF || !validateScenario(sc) {
			s.mu.Unlock()
			return failure(errors.New("Неверные шаги: от 1 до 6 разрешённых действий"))
		}
		for i:=range sc.Steps { sc.Steps[i]=canonicalStep(sc.Steps[i]) }
  if action == "create" && idx >= 0 {
			s.mu.Unlock()
			return failure(errors.New("Сценарий уже есть; используй явное обновление"))
		}
		if action == "update" && idx < 0 {
			s.mu.Unlock()
			return failure(errors.New("Сценарий не найден"))
		}
		if idx >= 0 {
			sc.Name = all[idx].Name
		}
		for i, old := range all {
			if i == idx {
				continue
			}
			if normalized(old.Name) == normalized(sc.Name) || (sc.Trigger != "" && (normalized(sc.Trigger) == normalized(old.Name) || normalized(sc.Trigger) == normalized(old.Trigger))) || (old.Trigger != "" && normalized(sc.Name) == normalized(old.Trigger)) {
				s.mu.Unlock()
				return failure(errors.New("Название или фраза уже используется"))
			}
		}
		if idx >= 0 {
			all[idx] = sc
		} else {
			if len(all) >= 40 {
				s.mu.Unlock()
				return failure(errors.New("Лимит 40 сценариев"))
			}
			all = append(all, sc)
		}
		e = s.save(all)
		s.mu.Unlock()
		if e != nil {
			return failure(e)
		}
		return ok(object{"saved": true, "scenario": sc, "note": "Сохранено, не запущено"})
	case "delete":
		if idx < 0 {
			s.mu.Unlock()
			return failure(errors.New("Сценарий не найден"))
		}
		all = append(all[:idx], all[idx+1:]...)
		e = s.save(all)
		s.mu.Unlock()
		if e != nil {
			return failure(e)
		}
		return ok(object{"deleted": true})
	case "run":
		if idx < 0 {
			s.mu.Unlock()
			return failure(errors.New("Сценарий не найден"))
		}
		sc := all[idx]
		s.mu.Unlock()
		if !validateScenario(sc) {
			return failure(errors.New("Сценарий содержит недопустимые действия"))
		}
		results := []object{}
		for i, st := range sc.Steps {
			if ctx.Err() != nil {
				return object{"ok": false, "completed": i, "results": results, "error": "Сценарий прерван"}
			}
			r := run(ctx, canonicalStep(st))
			results = append(results, object{"step": i + 1, "tool": st.Tool, "result": r})
			if r["ok"] != true {
				return object{"ok": false, "completed": i, "results": results, "error": fmt.Sprintf("Шаг %d не подтверждён; следующие шаги отменены", i+1)}
			}
		}
		return ok(object{"completed": len(results), "results": results, "name": sc.Name})
	default:
		s.mu.Unlock()
		return failure(errors.New("Неизвестная операция сценария"))
	}
}
