package main

import (
	"context"
	"encoding/json"
	"errors"



	"os"
	"path/filepath"
	"regexp"
	"strconv"
 "math"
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
type musicCommands interface {
 Status(ctx context.Context, wait string)(musicStatus,error)
 Submit(ctx context.Context, body object)(string,error)
 Paired(code string)bool
}
type musicBridge struct {
 path string
 mu sync.Mutex
 service musicCommands
}
var pairingCode=regexp.MustCompile(`^[a-f0-9]{32}$`)
func (m *musicBridge) pair(ctx context.Context, code string) object {
	m.mu.Lock()
	defer m.mu.Unlock()
	code = strings.TrimSpace(code)
	if !pairingCode.MatchString(code) {
		return failure(errors.New("Нужен 32-символьный код подключения Music Flow"))
	}
	if m.service==nil || !m.service.Paired(code){return failure(errors.New("Music Flow отклонил код сопряжения"))}
 s,e:=m.service.Status(ctx,"");if e!=nil{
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
	if m.service==nil {return failure(errors.New("Музыкальный модуль недоступен"))}
 s,e:=m.service.Status(ctx,"")
 if e!=nil{return failure(e)}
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
		body["action"] = action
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
 next,e:=m.sendMusicCommand(ctx,s.AckWait,body)
 if e!=nil{return failure(e)}
 if selected!=nil{
  // Wait briefly for the player snapshot to catch up with the confirmed selection.
  until:=time.Now().Add(2*time.Second)
  for (!sameMusicTrack(next.State.Track,*selected)||next.State.Playing==nil) && time.Now().Before(until){
   select{case <-ctx.Done():return failure(errors.New("Выбор принят, воспроизведение не подтверждено"));case <-time.After(150*time.Millisecond):}
   var fresh musicStatus
   if x,err:=m.service.Status(ctx,"");err==nil{fresh=x;next=fresh}
  }
  if !sameMusicTrack(next.State.Track,*selected)||next.State.Playing==nil{
   return object{"ok":false,"error":"Выбор трека принят, но его состояние не подтверждено","state":musicState(next)}
  }
  if !*next.State.Playing{
   // select_track may select without resuming. Request play only after the selected
   // identity and paused state have both been observed. Use an idempotent play.
   next,e=m.sendMusicCommand(ctx,next.AckWait,object{"action":"play"})
   if e!=nil{return failure(e)}
  }
  if !sameMusicTrack(next.State.Track,*selected)||next.State.Playing==nil||!*next.State.Playing{
   return object{"ok":false,"error":"Выбор трека принят, но воспроизведение не подтверждено","state":musicState(next)}
  }
 }
 if !next.Online{return failure(errors.New("Плеер отключён до подтверждения"))}
 if action=="play" || action=="pause"{if next.State.Playing==nil || *next.State.Playing!=(action=="play"){return failure(errors.New("Воспроизведение не подтверждено"))}}
 if action=="volume"{n,_:=strconv.Atoi(value);if next.State.Volume==nil || math.Abs(*next.State.Volume-float64(n))>2{return failure(errors.New("Громкость не подтверждена"))}}
 return ok(object{"status":"acknowledged","state":musicState(next)})
}

var musicCommandID=regexp.MustCompile(`^[a-zA-Z0-9_-]{1,128}$`)
func (m *musicBridge) sendMusicCommand(ctx context.Context,ackWait bool,body object)(musicStatus,error){
 var cmd struct{ ID string `json:"id"` }
 var zero musicStatus
 id,e:=m.service.Submit(ctx,body);if e!=nil{return zero,e};cmd.ID=id
 if cmd.ID==""{return zero,errors.New("Сервер не подтвердил приём команды")}
 deadline:=time.Now().Add(5*time.Second)
 for time.Now().Before(deadline){
  var next musicStatus
  wait:=""
  if ackWait&&musicCommandID.MatchString(cmd.ID){wait=cmd.ID}
  next,e=m.service.Status(ctx,wait);if e==nil&&next.Result!=nil&&next.Result.ID==cmd.ID{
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
