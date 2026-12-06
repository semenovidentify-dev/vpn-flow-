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
 "unicode"
)

// Protocol verified against MusicFlow 0.38.1 remote.js. No arbitrary routes, origins, or commands.
type musicTrack struct {
 ID json.RawMessage `json:"id"`
 Title string `json:"title"`
 Artist string `json:"artist"`
}
type musicStatus struct {
	Online bool `json:"online"`
	State  struct {
		Playing *bool    `json:"playing"`
		Volume  *float64 `json:"volume"`
		Track musicTrack `json:"track"`
  Playlist struct {
   Source string `json:"source"`
   Items []musicTrack `json:"items"`
  } `json:"playlist"`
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
	case "status", "play", "pause", "next", "previous", "volume", "find_track", "play_track", "play_artist":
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
 var selected *musicTrack
 if action=="find_track" || action=="play_track" || action=="play_artist" {
  if len([]rune(strings.TrimSpace(value)))<2 || len([]rune(value))>180 { return failure(errors.New("Укажи название трека или исполнителя")) }
  matches:=matchMusic(s.State.Playlist.Items,value,action=="play_artist")
  if len(matches)==0 { return object{"ok":false,"error":"В доступном списке Music Flow ничего не найдено","search_fallback":true} }
  results:=musicMatches(matches)
  if action=="find_track" { return ok(object{"matches":results,"source":short(s.State.Playlist.Source,80),"note":"Только список, предоставленный Music Flow"}) }
  if action=="play_track" && len(matches)>1 { return object{"ok":false,"error":"Несколько совпадений; уточни название и исполнителя","matches":results} }
  selected=&matches[0]
  body=object{"action":"select_track","value":selected.ID}
 }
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

 if selected!=nil && sameMusicTrack(s.State.Track,*selected) && s.State.Playing!=nil && *s.State.Playing {
  return ok(object{"status":"already_set","state":musicState(s)})
 }
 next,e:=m.sendMusicCommand(ctx,key,s.AckWait,body)
 if e!=nil{return failure(e)}
 if selected!=nil{
  // Wait briefly for the player snapshot to catch up with the confirmed selection.
  until:=time.Now().Add(2*time.Second)
  for (!sameMusicTrack(next.State.Track,*selected)||next.State.Playing==nil) && time.Now().Before(until){
   select{case <-ctx.Done():return failure(errors.New("Выбор принят, воспроизведение не подтверждено"));case <-time.After(150*time.Millisecond):}
   var fresh musicStatus
   if m.request(ctx,key,"status",nil,&fresh)==nil{next=fresh}
  }
  if !sameMusicTrack(next.State.Track,*selected)||next.State.Playing==nil{
   return object{"ok":false,"error":"Выбор трека принят, но его состояние не подтверждено","state":musicState(next)}
  }
  if !*next.State.Playing{
   // select_track may select without resuming. Toggle once only after the selected
   // identity and paused state have both been observed. Never retry a mutation.
   next,e=m.sendMusicCommand(ctx,key,next.AckWait,object{"action":"toggle"})
   if e!=nil{return failure(e)}
  }
  if !sameMusicTrack(next.State.Track,*selected)||next.State.Playing==nil||!*next.State.Playing{
   return object{"ok":false,"error":"Выбор трека принят, но воспроизведение не подтверждено","state":musicState(next)}
  }
 }
 return ok(object{"status":"acknowledged","state":musicState(next)})
}

var musicCommandID=regexp.MustCompile(`^[a-zA-Z0-9_-]{1,128}$`)
func (m *musicBridge) sendMusicCommand(ctx context.Context,key string,ackWait bool,body object)(musicStatus,error){
 var cmd struct{ ID string `json:"id"` }
 var zero musicStatus
 if e:=m.request(ctx,key,"command",body,&cmd);e!=nil{return zero,e}
 if cmd.ID==""{return zero,errors.New("Сервер не подтвердил приём команды")}
 deadline:=time.Now().Add(5*time.Second)
 for time.Now().Before(deadline){
  var next musicStatus
  path:="status"
  if ackWait&&musicCommandID.MatchString(cmd.ID){path+="?wait="+cmd.ID}
  if e:=m.request(ctx,key,path,nil,&next);e==nil&&next.Result!=nil&&next.Result.ID==cmd.ID{
   if !next.Result.OK{return zero,errors.New("Плеер не выполнил команду")}
   return next,nil
  }
  select{case <-ctx.Done():return zero,errors.New("Команда отправлена, подтверждение не получено; не повторяй автоматически");case <-time.After(300*time.Millisecond):}
 }
 return zero,errors.New("Команда отправлена, подтверждение не получено; не повторяй автоматически")
}

func musicWords(s string) string {
 s=strings.ReplaceAll(strings.ToLower(s),"ё","е")
 s=strings.Map(func(r rune) rune { if unicode.IsLetter(r)||unicode.IsDigit(r) { return r };return ' ' },s)
 fields:=strings.Fields(s)
 for i,w:=range fields { switch w {case "ii","іі","два":fields[i]="2";case "iii","ііі","три":fields[i]="3";case "iv","четыре":fields[i]="4";case "гуф":fields[i]="guf";case "славецкий","словетский","славетский","slovetskiy","slovetsky":fields[i]="словецкий"} }
 return strings.Join(fields," ")
}
func sameMusicTrack(a,b musicTrack) bool {
 if len(a.ID)>0 && string(a.ID)!="null" && len(b.ID)>0 && string(b.ID)!="null" { return string(a.ID)==string(b.ID) }
 return musicWords(a.Title)==musicWords(b.Title)&&musicWords(a.Artist)==musicWords(b.Artist)&&a.Title!=""
}
func matchMusic(items []musicTrack,q string,artistOnly bool) []musicTrack {
 q=musicWords(q); if q=="" { return nil }
 var exact,partial []musicTrack
 seen:=map[string]bool{}
 for _,t:=range items {
  var id any
  if json.Unmarshal(t.ID,&id)!=nil {continue}; switch v:=id.(type){case string:if strings.TrimSpace(v)==""||len(v)>200 {continue};case float64: default:continue}
  if seen[string(t.ID)] {continue};seen[string(t.ID)]=true
  a,b:=musicWords(t.Artist),musicWords(t.Title)
  text:=a+" "+b; if artistOnly { text=a }
  if q==text||(!artistOnly&&(q==b||q==b+" "+a)) {exact=append(exact,t);continue}
  match:=true;for _,w:=range strings.Fields(q){if !strings.Contains(" "+text+" "," "+w+" "){match=false;break}}
  if match {partial=append(partial,t)}
 }
 if len(exact)>0 {return exact};return partial
}
func musicMatches(items []musicTrack) []object {
 out:=[]object{}; for _,t:=range items {if len(out)>=10{break};out=append(out,object{"title":short(t.Title,180),"artist":short(t.Artist,180)})};return out
}
