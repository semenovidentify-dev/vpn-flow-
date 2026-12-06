package main

import (
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestProfile(t *testing.T) {
	m := &memoryStore{path: filepath.Join(t.TempDir(), "memory.json")}
	if m.profile("get", "", "")["ok"] != true {
		t.Fatal("get")
	}
	if m.profile("set", "name", "Максим")["ok"] != true {
		t.Fatal("name")
	}
	if m.profile("set", "style", "Кратко, по делу")["ok"] != true {
		t.Fatal("style")
	}
	n := &memoryStore{path: m.path}
	p := n.profile("get", "", "")["profile"].(userProfile)
	if p.Name != "Максим" || p.Style != "Кратко, по делу" {
		t.Fatal(p)
	}
	if n.profile("set", "name", strings.Repeat("a", 81))["ok"] != false {
		t.Fatal("bounds")
	}
	if n.profile("set", "command", "rm")["ok"] != false {
		t.Fatal("allowlist")
	}
	if n.profile("set", "name", "")["ok"] != true {
		t.Fatal("clear")
	}
	f := filepath.Join(filepath.Dir(m.path), "profile.json")
	if err := os.WriteFile(f, []byte("invalid"), 0600); err != nil {
		t.Fatal(err)
	}
	if n.profile("set", "name", "X")["ok"] != false {
		t.Fatal("corruption")
	}
}
