package main

import (
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"path/filepath"
	"strings"
	"testing"
)

func TestMusic(t *testing.T) {
	key := strings.Repeat("a", 32)
	playing := false
 volume:=50.0
	action := ""
	calls := 0
	h := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Header.Get("Authorization") != "Bearer "+key {
			w.WriteHeader(401)
			return
		}
		switch r.URL.Path {
		case "/api/status":
			v := object{"online": true, "state": object{"playing": playing, "volume": volume, "track": object{"title": "Test", "artist": "Artist"}}}
			if action != "" {
				v["result"] = object{"id": "cmd-1", "ok": true}
			}
			json.NewEncoder(w).Encode(v)
		case "/api/command":
			calls++
			var b object
			json.NewDecoder(r.Body).Decode(&b)
			action = b["action"].(string)
			if action=="play" || action=="pause"{playing=action=="play"}
 if action=="volume"{volume=b["value"].(float64)}
			if action == "volume" && b["value"] != float64(35) {
				t.Error(b)
			}
			json.NewEncoder(w).Encode(object{"id": "cmd-1"})
		default:
			w.WriteHeader(404)
		}
	}))
	defer h.Close()
	m := &musicBridge{path: filepath.Join(t.TempDir(), "music.key"), service: &fixtureMusicClient{base:h.URL,client:h.Client(),key:key}}
	ctx := context.Background()
	if m.pair(ctx, strings.Repeat("b",32))["ok"] != false {
		t.Fatal("missing auth accepted")
	}
	if m.pair(ctx, key)["ok"] != true {
		t.Fatal("pair")
	}
	if m.command(ctx, "play", "")["ok"] != true || action != "play" || !playing {
		t.Fatal("play")
	}
	if m.command(ctx, "play", "")["ok"] != true || calls != 1 {
		t.Fatal("duplicate toggle")
	}
	if m.command(ctx, "pause", "")["ok"] != true || playing {
		t.Fatal("pause")
	}
	if m.command(ctx, "volume", "35")["ok"] != true || action != "volume" {
		t.Fatal("volume")
	}
	if m.command(ctx, "volume", "101")["ok"] != false {
		t.Fatal("invalid volume")
	}
	if m.command(ctx, "shutdown", "")["ok"] != false {
		t.Fatal("unknown command")
	}
}
