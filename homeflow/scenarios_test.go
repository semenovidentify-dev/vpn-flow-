package main

import (
	"context"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestScenarios(t *testing.T) {
	s := &scenarioStore{path: filepath.Join(t.TempDir(), "scenarios.json")}
	ctx := context.Background()
	var calls []string
	run := func(_ context.Context, st scenarioStep) object { calls = append(calls, st.Tool); return ok(object{}) }
	args := map[string]string{"action": "create", "name": "Работа", "trigger": "Начинаем работать", "steps": `[{"tool":"display","args":{"action":"on"}},{"tool":"music","args":{"action":"volume","value":"30"}}]`}
	if r := s.command(ctx, args, run); r["ok"] != true || len(calls) != 0 {
		t.Fatal(r)
	}
	if f, e := os.Stat(s.path); e != nil || f.Mode().Perm() != 0600 {
		t.Fatal("permissions")
	}
	if s.command(ctx, args, run)["ok"] != false {
		t.Fatal("duplicate")
	}
	s = &scenarioStore{path: s.path}
	if r := s.command(ctx, map[string]string{"action": "run", "name": "начинаем работать"}, run); r["ok"] != true || strings.Join(calls, ",") != "display,music" {
		t.Fatal(r, calls)
	}
	calls = nil
	bad := func(_ context.Context, st scenarioStep) object {
		calls = append(calls, st.Tool)
		return object{"ok": false}
	}
	if r := s.command(ctx, map[string]string{"action": "run", "name": "Работа"}, bad); r["ok"] != false || len(calls) != 1 {
		t.Fatal(r, calls)
	}
	for _, steps := range []string{`[{"tool":"shell","args":{"action":"rm"}}]`, `[{"tool":"music","args":{"action":"volume","value":"101"}}]`, `[{"tool":"display","args":{"action":"on","shell":"rm"}}]`, `[{"tool":"display","args":{"action":"on"}}] garbage`} {
		args["name"] = "Bad"
		args["steps"] = steps
		if s.command(ctx, args, run)["ok"] != false {
			t.Fatal(steps)
		}
	}
	if s.command(ctx, map[string]string{"action": "delete", "name": "Работа"}, run)["ok"] != true {
		t.Fatal("delete")
	}
	if len(s.command(ctx, map[string]string{"action": "list"}, run)["scenarios"].([]scenario)) != 0 {
		t.Fatal("not removed")
	}
}
