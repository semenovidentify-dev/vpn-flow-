package main

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"os"
	"path/filepath"
	"regexp"
	"strconv"
	"strings"
	"sync"
	"time"
)

// Protocol verified against MusicFlow 0.38.1 remote.js. No arbitrary routes, origins, or commands.
type musicStatus struct {
	Online bool `json:"online"`
	State  struct {
		Playing *bool    `json:"playing"`
		Volume  *float64 `json:"volume"`
		Track   struct {
			Title  string `json:"title"`
			Artist string `json:"artist"`
		} `json:"track"`
	} `json:"state"`
	Result *struct {
		ID    string `json:"id"`
		OK    bool   `json:"ok"`
		Error string `json:"error"`
	} `json:"result"`
	AckWait bool `json:"ack_wait"`
}
type musicBridge struct {
	path, base string
	mu         sync.Mutex
	client     *http.Client
}

var pairingCode = regexp.MustCompile(`^[a-f0-9]{32}$`)

func defaultMusic() *musicBridge {
	home, _ := os.UserHomeDir()
	return &musicBridge{path: filepath.Join(home, "Library", "Application Support", "Home Flow", "music.key"), base: "http://127.0.0.1:8765", client: &http.Client{Timeout: 3 * time.Second, CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse }, Transport: &http.Transport{Proxy: nil}}}
}
func (m *musicBridge) request(ctx context.Context, key, path string, body object, out any) error {
	var rd io.Reader
	method := "GET"
	if body != nil {
		b, e := json.Marshal(body)
		if e != nil {
			return e
		}
		rd = strings.NewReader(string(b))
		method = "POST"
	}
	req, e := http.NewRequestWithContext(ctx, method, m.base+"/api/"+path, rd)
	if e != nil {
		return e
	}
	req.Header.Set("Authorization", "Bearer "+key)
	if body != nil {
		req.Header.Set("Content-Type", "application/json")
	}
	res, e := m.client.Do(req)
	if e != nil {
		return errors.New("Music Flow недоступен. Проверь, что его Mac-приложение запущено")
	}
	defer res.Body.Close()
	if res.StatusCode == 401 || res.StatusCode == 403 {
		return errors.New("Music Flow отклонил код сопряжения")
	}
	if res.StatusCode != 200 {
		return fmt.Errorf("Music Flow вернул HTTP %d", res.StatusCode)
	}
	if e = json.NewDecoder(io.LimitReader(res.Body, 1<<20)).Decode(out); e != nil {
		return errors.New("Непонятный ответ Music Flow")
	}
	return nil
}
func (m *musicBridge) pair(ctx context.Context, code string) object {
	m.mu.Lock()
	defer m.mu.Unlock()
	code = strings.TrimSpace(code)
	if !pairingCode.MatchString(code) {
		return failure(errors.New("Нужен 32-символьный код подключения Music Flow"))
	}
	var s musicStatus
	if e := m.request(ctx, code, "status", nil, &s); e != nil {
		return failure(e)
	}
	if e := os.MkdirAll(filepath.Dir(m.path), 0700); e != nil {
		return failure(e)
	}
	f, e := os.CreateTemp(filepath.Dir(m.path), ".music-")
	if e != nil {
		return failure(e)
	}
	defer os.Remove(f.Name())
	if _, e = f.WriteString(code); e != nil {
		f.Close()
		return failure(e)
	}
	if e = f.Close(); e != nil {
		return failure(e)
	}
	if e = os.Rename(f.Name(), m.path); e != nil {
		return failure(e)
	}
	return ok(object{"paired": true, "online": s.Online})
}
func musicState(s musicStatus) object {
	return object{"online": s.Online, "playing": s.State.Playing, "volume": s.State.Volume, "title": short(s.State.Track.Title, 180), "artist": short(s.State.Track.Artist, 180)}
}
func (m *musicBridge) command(ctx context.Context, action, value string) object {
	m.mu.Lock()
	defer m.mu.Unlock()
	switch action {
	case "status", "play", "pause", "next", "previous", "volume":
	default:
		return failure(errors.New("Недопустимая команда Music Flow"))
	}
	keyRaw, e := os.ReadFile(m.path)
	if e != nil || !pairingCode.MatchString(strings.TrimSpace(string(keyRaw))) {
		return failure(errors.New("Сначала введи код подключения Music Flow в настройках Home Flow"))
	}
	key := strings.TrimSpace(string(keyRaw))
	var s musicStatus
	if e = m.request(ctx, key, "status", nil, &s); e != nil {
		return failure(e)
	}
	if !s.Online {
		return failure(errors.New("Яндекс Музыка не подключена к Music Flow"))
	}
	if action == "status" {
		return ok(musicState(s))
	}
	wire := action
	body := object{"action": wire}
	if action == "play" || action == "pause" {
		if s.State.Playing == nil {
			return failure(errors.New("Не удалось определить состояние музыки"))
		}
		want := action == "play"
		if *s.State.Playing == want {
			return ok(object{"status": "already_set", "state": musicState(s)})
		}
		body["action"] = "toggle"
	}
	if action == "volume" {
		v, e := strconv.Atoi(value)
		if e != nil || v < 0 || v > 100 {
			return failure(errors.New("Громкость должна быть целым числом 0–100"))
		}
		body["value"] = v
	}
	var cmd struct {
		ID string `json:"id"`
	}
	if e = m.request(ctx, key, "command", body, &cmd); e != nil {
		return failure(e)
	}
	if cmd.ID == "" {
		return failure(errors.New("Сервер не подтвердил приём команды"))
	}
	deadline := time.Now().Add(5 * time.Second)
	for time.Now().Before(deadline) {
		var next musicStatus
		path := "status"
		if s.AckWait && regexp.MustCompile(`^[a-zA-Z0-9_-]{1,128}$`).MatchString(cmd.ID) {
			path += "?wait=" + cmd.ID
		}
		if e = m.request(ctx, key, path, nil, &next); e == nil && next.Result != nil && next.Result.ID == cmd.ID {
			if !next.Result.OK {
				return failure(errors.New("Плеер не выполнил команду"))
			}
			return ok(object{"status": "acknowledged", "state": musicState(next)})
		}
		select {
		case <-ctx.Done():
			return failure(errors.New("Команда отправлена, подтверждение не получено; не повторяй автоматически"))
		case <-time.After(300 * time.Millisecond):
		}
	}
	return failure(errors.New("Команда отправлена, подтверждение не получено; не повторяй автоматически"))
}
