package main

import (
	"context"
	"encoding/json"
	"errors"
	"io"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestSmartHome(t *testing.T) {
	calls := 0
	key := "test-secret-token"
	api := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Header.Get("Authorization") != "Bearer "+key {
			w.WriteHeader(401)
			return
		}
		switch r.URL.Path {
		case "/v1.0/user/info":
			io.WriteString(w, `{"status":"ok","rooms":[{"id":"r1","name":"Спальня"},{"id":"r2","name":"Кухня"}],"devices":[{"id":"l1","name":"Лампа","room":"r1","type":"devices.types.light","capabilities":[{"type":"devices.capabilities.on_off"}]},{"id":"l2","name":"Лампа","room":"r2","type":"devices.types.light","capabilities":[{"type":"devices.capabilities.on_off"}]},{"id":"s1","name":"Розетка","type":"devices.types.socket","capabilities":[{"type":"devices.capabilities.on_off"}]}]}`)
		case "/v1.0/devices/l1":
			io.WriteString(w, `{"status":"ok","id":"l1","name":"Лампа","state":"offline","type":"devices.types.light"}`)
		case "/v1.0/devices/actions":
			calls++
			var v struct {
				Devices []struct {
					ID      string `json:"id"`
					Actions []struct {
						State struct {
							Value bool `json:"value"`
						} `json:"state"`
					} `json:"actions"`
				} `json:"devices"`
			}
			if json.NewDecoder(r.Body).Decode(&v) != nil || r.Method != "POST" {
				t.Error("invalid request")
			}
			var out []object
			for _, d := range v.Devices {
				if d.ID == "s1" {
					t.Error("socket not selected")
				}
				if !d.Actions[0].State.Value {
					t.Error("wrong power value")
				}
				if d.ID == "l1" {
					out = append(out, object{"id": d.ID, "action_result": object{"status": "ERROR", "error_code": "DEVICE_UNREACHABLE"}})
				} else {
					out = append(out, object{"id": d.ID, "capabilities": []object{{"type": onOff, "state": object{"instance": "on", "action_result": object{"status": "DONE"}}}}})
				}
			}
			json.NewEncoder(w).Encode(object{"status": "ok", "devices": out})
		default:
			w.WriteHeader(404)
		}
	}))
	defer api.Close()
	h := &smartHome{path: filepath.Join(t.TempDir(), "yandex.key"), base: api.URL, client: api.Client()}
	ctx := context.Background()
	if h.command(ctx, "list", "")["ok"] != false {
		t.Fatal("unpaired")
	}
	if h.pair(ctx, "wrong-token-here")["ok"] != false {
		t.Fatal("bad token")
	}
	if h.pair(ctx, key)["ok"] != true {
		t.Fatal("pair")
	}
	if f, e := os.Stat(h.path); e != nil || f.Mode().Perm() != 0600 {
		t.Fatal("permissions")
	}
	if h.command(ctx, "on", "Лампа")["ok"] != false || calls != 0 {
		t.Fatal("ambiguous")
	}
	if r := h.command(ctx, "status", "Спальня Лампа"); r["ok"] != true || r["device"].(object)["state"] != "offline" {
		t.Fatal(r)
	}
	r := h.command(ctx, "on", "all_lights")
	if r["ok"] != false || calls != 1 {
		t.Fatal(r)
	}
	b, _ := json.Marshal(r)
	if !strings.Contains(string(b), "Устройство не отвечает") || strings.Contains(string(b), key) {
		t.Fatal(string(b))
	}
	if r = h.command(ctx, "on", "Кухня Лампа"); r["ok"] != true {
		t.Fatal(r)
	}
	if r = h.command(ctx, "on", "missing"); r["ok"] != false || calls != 2 {
		t.Fatal(r)
	}
}
func TestLaunchAllowlist(t *testing.T) {
	calls := []string{}
	runner := func(_ context.Context, s string) error {
		calls = append(calls, s)
		if s == "Telegram" {
			return errors.New("not installed")
		}
		return nil
	}
	if launchMac(context.Background(), "telegram", runner)["ok"] != true || strings.Join(calls, ",") != "Telegram,Telegram Desktop" {
		t.Fatal(calls)
	}
	if launchMac(context.Background(), "/bin/sh", runner)["ok"] != false || len(calls) != 2 {
		t.Fatal("arbitrary app")
	}
}

func TestSensorProperties(t *testing.T) {
	var d smartDevice
	if json.Unmarshal([]byte(`{"id":"sensor","name":"Датчик","type":"devices.types.sensor","state":"online","properties":[{"type":"devices.properties.float","parameters":{"instance":"temperature","unit":"unit.temperature.celsius"},"state":{"instance":"temperature","value":22.4},"last_updated":1796500000}]}`), &d) != nil {
		t.Fatal("parse")
	}
	p := summaryDevice(d, "")["properties"].([]object)[0]
	if p["available"] != true || p["value"] != 22.4 || p["last_updated"] == nil {
		t.Fatal(p)
	}
	d.State = "offline"
	p = summaryDevice(d, "")["properties"].([]object)[0]
	if p["available"] != false || p["value"] != nil {
		t.Fatal(p)
	}
	if supportedSwitch(d) {
		t.Fatal("sensor power")
	}
}
