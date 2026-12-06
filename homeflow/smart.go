package main

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"time"
)

const onOff = "devices.capabilities.on_off"

type smartHome struct {
	path, base string
	client     *http.Client
	mu         sync.Mutex
}
type smartDevice struct {
	ID           string `json:"id"`
	Name         string `json:"name"`
	Type         string `json:"type"`
	State        string `json:"state"`
	Room         string `json:"room"`
	Household    string `json:"household_id"`
	ActionResult struct {
		Status string `json:"status"`
		Code   string `json:"error_code"`
	} `json:"action_result"`
	Aliases    []string `json:"aliases"`
	Properties []struct {
		Type       string `json:"type"`
		Parameters struct {
			Instance string `json:"instance"`
			Unit     string `json:"unit"`
		} `json:"parameters"`
		State *struct {
			Instance string `json:"instance"`
			Value    any    `json:"value"`
		} `json:"state"`
		LastUpdated float64 `json:"last_updated"`
	} `json:"properties"`
	Capabilities []struct {
		Type  string `json:"type"`
		State struct {
			Instance string `json:"instance"`
			Value    any    `json:"value"`
			Result   struct {
				Status string `json:"status"`
				Code   string `json:"error_code"`
			} `json:"action_result"`
		} `json:"state"`
	} `json:"capabilities"`
}
type smartResponse struct {
	Status  string        `json:"status"`
	Devices []smartDevice `json:"devices"`
	Rooms   []struct {
		ID   string `json:"id"`
		Name string `json:"name"`
	} `json:"rooms"`
	smartDevice
}

func defaultSmart() *smartHome {
	home, _ := os.UserHomeDir()
	return &smartHome{path: filepath.Join(home, "Library", "Application Support", "Home Flow", "yandex.key"), base: "https://api.iot.yandex.net", client: &http.Client{Timeout: 6 * time.Second, CheckRedirect: func(*http.Request, []*http.Request) error { return errors.New("redirect blocked") }}}
}
func (h *smartHome) request(ctx context.Context, key, path string, body any) (smartResponse, error) {
	var v smartResponse
	var r io.Reader
	method := "GET"
	if body != nil {
		b, e := json.Marshal(body)
		if e != nil {
			return v, e
		}
		r = bytes.NewReader(b)
		method = "POST"
	}
	req, e := http.NewRequestWithContext(ctx, method, h.base+path, r)
	if e != nil {
		return v, e
	}
	req.Header.Set("Authorization", "Bearer "+key)
	req.Header.Set("Accept", "application/json")
	if body != nil {
		req.Header.Set("Content-Type", "application/json")
	}
	res, e := h.client.Do(req)
	if e != nil {
		return v, errors.New("API Яндекса недоступен")
	}
	defer res.Body.Close()
	switch res.StatusCode {
	case 401, 403:
		return v, errors.New("Проверь OAuth-токен и права iot:view, iot:control")
	case 200:
	default:
		return v, fmt.Errorf("API Яндекса вернул HTTP %d", res.StatusCode)
	}
	b, e := io.ReadAll(io.LimitReader(res.Body, 2<<20))
	if e != nil || json.Unmarshal(b, &v) != nil || v.Status != "ok" {
		return v, errors.New("Яндекс не подтвердил запрос")
	}
	return v, nil
}
func (h *smartHome) pair(ctx context.Context, key string) object {
	h.mu.Lock()
	defer h.mu.Unlock()
	key = strings.TrimSpace(key)
	if len(key) < 10 || len(key) > 2048 || strings.ContainsAny(key, " \r\n\t") {
		return failure(errors.New("Нужен OAuth-токен Яндекса, без пробелов"))
	}
	v, e := h.request(ctx, key, "/v1.0/user/info", nil)
	if e != nil {
		return failure(e)
	}
	if e = os.MkdirAll(filepath.Dir(h.path), 0700); e != nil {
		return failure(e)
	}
	f, e := os.CreateTemp(filepath.Dir(h.path), ".yandex-")
	if e != nil {
		return failure(e)
	}
	defer os.Remove(f.Name())
	_, e = f.WriteString(key)
	ce := f.Close()
	if e != nil {
		return failure(e)
	}
	if ce != nil {
		return failure(ce)
	}
	if e = os.Rename(f.Name(), h.path); e != nil {
		return failure(e)
	}
	return ok(object{"count": len(v.Devices), "note": "Доступ на чтение проверен. Управление проверяется при первой команде."})
}
func isLight(d smartDevice) bool {
	return d.Type == "devices.types.light" || strings.HasPrefix(d.Type, "devices.types.light.")
}
func canSwitch(d smartDevice) bool {
	for _, c := range d.Capabilities {
		if c.Type == onOff {
			return true
		}
	}
	return false
}
func supportedSwitch(d smartDevice) bool {
	return canSwitch(d) && (isLight(d) || d.Type == "devices.types.socket" || d.Type == "devices.types.thermostat.ac")
}
func normalized(s string) string { return strings.ToLower(strings.Join(strings.Fields(s), " ")) }
func summaryDevice(d smartDevice, room string) object {
	r := object{"name": d.Name, "type": d.Type, "room": room, "state": d.State, "can_switch": supportedSwitch(d)}
	props := []object{}
	for _, p := range d.Properties {
		instance := p.Parameters.Instance
		if p.State != nil && instance == "" {
			instance = p.State.Instance
		}
		if instance == "" {
			continue
		}
		item := object{"instance": instance, "unit": p.Parameters.Unit, "available": false}
		if p.LastUpdated > 0 {
			item["last_updated"] = time.Unix(int64(p.LastUpdated), 0).Format(time.RFC3339)
		}
		if p.State != nil && p.State.Value != nil && d.State == "online" && p.LastUpdated > 0 {
			switch p.State.Value.(type) {
			case float64, bool, string:
				item["value"] = p.State.Value
				item["available"] = true
			}
		}
		props = append(props, item)
	}
	if len(props) > 0 {
		r["properties"] = props
	}
	if d.State != "online" {
		r["note"] = "Устройство не подтверждено в сети; не считать показания текущими"
	}
	for _, c := range d.Capabilities {
		if d.State == "online" && c.Type == onOff && c.State.Instance == "on" {
			if b, yes := c.State.Value.(bool); yes {
				r["on"] = b
			}
		}
	}
	return r
}
func (h *smartHome) command(ctx context.Context, action, target string) object {
	h.mu.Lock()
	defer h.mu.Unlock()
	if action != "list" && action != "status" && action != "on" && action != "off" {
		return failure(errors.New("Неизвестная команда умного дома"))
	}
	b, e := os.ReadFile(h.path)
	if e != nil {
		return failure(errors.New("Яндекс Дом не подключён. Введи токен в настройках Home Flow."))
	}
	key := strings.TrimSpace(string(b))
	v, e := h.request(ctx, key, "/v1.0/user/info", nil)
	if e != nil {
		return failure(e)
	}
	rooms := map[string]string{}
	for _, r := range v.Rooms {
		rooms[r.ID] = r.Name
	}
	devices := []object{}
	matches := []smartDevice{}
	t := normalized(target)
	for _, d := range v.Devices {
		if len(devices) < 60 {
			devices = append(devices, summaryDevice(d, rooms[d.Room]))
		}
		if d.ID == "" {
			continue
		}
		if t == "all_lights" && isLight(d) {
			matches = append(matches, d)
			continue
		}
		if t == "" {
			continue
		}
		matched := t == normalized(d.Name) || t == normalized(rooms[d.Room]+" "+d.Name)
		for _, a := range d.Aliases {
			matched = matched || t == normalized(a)
		}
		if matched {
			matches = append(matches, d)
		}
	}
	if action == "list" {
		return ok(object{"devices": devices, "count": len(v.Devices)})
	}
	if len(matches) == 0 {
		return object{"ok": false, "error": "Устройство не найдено; уточни название", "devices": devices}
	}
	if len(matches) > 1 && t != "all_lights" {
		return object{"ok": false, "error": "Несколько устройств с таким названием; уточни комнату и имя", "devices": devices}
	}
	if t == "all_lights" {
		homes := map[string]bool{}
		for _, d := range matches {
			homes[d.Household] = true
		}
		if len(homes) > 1 {
			return failure(errors.New("Лампы находятся в разных домах; уточни конкретное устройство"))
		}
	}
	if len(matches) > 30 {
		return failure(errors.New("Слишком много устройств; уточни команду"))
	}
	if action == "status" {
		if len(matches) != 1 {
			return failure(errors.New("Уточни одно устройство для проверки статуса"))
		}
		d, e := h.request(ctx, key, "/v1.0/devices/"+url.PathEscape(matches[0].ID), nil)
		if e != nil {
			return failure(e)
		}
		return ok(object{"device": summaryDevice(d.smartDevice, rooms[matches[0].Room])})
	}
	payload := []object{}
	results := []object{}
	for _, d := range matches {
		if !supportedSwitch(d) {
			results = append(results, object{"name": d.Name, "ok": false, "error": "Нет управления питанием"})
			continue
		}
		if d.State == "offline" {
			results = append(results, object{"name": d.Name, "ok": false, "error": "Устройство не в сети"})
			continue
		}
		payload = append(payload, object{"id": d.ID, "actions": []object{{"type": onOff, "state": object{"instance": "on", "value": action == "on"}}}})
	}
	if len(payload) > 0 {
		ack, e := h.request(ctx, key, "/v1.0/devices/actions", object{"devices": payload})
		if e != nil {
			return object{"ok": false, "error": e.Error() + "; выполнение не подтверждено", "devices": results}
		}
		for _, p := range payload {
			id := p["id"].(string)
			name := ""
			for _, d := range matches {
				if d.ID == id {
					name = d.Name
					break
				}
			}
			r := object{"name": name, "ok": false, "error": "Нет подтверждения от устройства"}
			for _, d := range ack.Devices {
				if d.ID != id {
					continue
				}
				if d.ActionResult.Status == "ERROR" {
					r["error"] = smartError(d.ActionResult.Code)
					continue
				}
				for _, c := range d.Capabilities {
					if c.Type != onOff || c.State.Instance != "on" {
						continue
					}
					if c.State.Result.Status == "DONE" {
						r = object{"name": name, "ok": true}
					} else if c.State.Result.Status == "ERROR" {
						r["error"] = smartError(c.State.Result.Code)
					}
				}
			}
			results = append(results, r)
		}
	}
	all := len(results) > 0
	for _, r := range results {
		all = all && r["ok"] == true
	}
	return object{"ok": all, "devices": results, "note": "Подтверждай только успешно выполненные действия; при частичном результате перечисли ошибки."}
}

func smartError(code string) string {
	switch code {
	case "DEVICE_UNREACHABLE":
		return "Устройство не отвечает. Проверь питание и Wi-Fi"
	case "DEVICE_NOT_FOUND":
		return "Устройство не найдено"
	case "DEVICE_BUSY":
		return "Устройство занято"
	case "INVALID_ACTION":
		return "Устройство не поддерживает эту команду"
	}
	return "Яндекс отклонил команду: " + short(code, 100)
}
