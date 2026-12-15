// Package musicflow implements the Chrome player and favorites command channels.
package musicflow

import (
	"crypto/rand"
	"context"
	"encoding/hex"
	"encoding/json"
	"errors"

	"io"


	"regexp"
	"strings"
	"sync"
	"time"
)

const maxPage = 50
const maxBody = 256 << 10
const ttl = 20 * time.Second
const maxPending = 10

var identifier = regexp.MustCompile(`^[0-9]{1,24}(:[0-9]{1,24})?$`)
var revision = regexp.MustCompile(`^[A-Za-z0-9._-]{1,80}$`)
var cursor = regexp.MustCompile(`^[A-Za-z0-9._~+/=-]{1,160}$`)

type Track struct {
	ID         string `json:"id"`
	Title      string `json:"title"`
	Artist     string `json:"artist"`
	Cover      string `json:"cover"`
	Selectable bool   `json:"selectable"`
}
type Page struct {
	Source     string  `json:"source"`
	Items      []Track `json:"items"`
	NextCursor *string `json:"next_cursor"`
	Revision   string  `json:"revision"`
}
type Selection struct {
	ID       string `json:"id"`
	Revision string `json:"revision"`
}
type PageRequest struct {
	Cursor   string `json:"cursor"`
	Revision string `json:"revision"`
}
type Command struct {
	ID      string          `json:"id"`
	Action  string          `json:"action"`
	Value   json.RawMessage `json:"value"`
	created time.Time
}
type Result struct {
	ID    string `json:"id"`
	OK    bool   `json:"ok"`
	Error string `json:"error"`
}
type State map[string]json.RawMessage

type Channel struct {
	mu          sync.Mutex
	favorites bool
	now         func() time.Time
	state       State
	last        time.Time
	pending     []Command
	inflight    map[string]Command
	results     map[string]Result
	resultOrder []string
	notify      chan struct{}
}

func New(favorites bool) *Channel {
 return &Channel{favorites:favorites, now:time.Now, state:State{}, inflight:map[string]Command{}, results:map[string]Result{}, notify:make(chan struct{})}
}
func Token() string {
	var b [24]byte
	if _, e := rand.Read(b[:]); e != nil {
		panic(e)
	}
	return hex.EncodeToString(b[:])
}
func (l *Channel) signal() { close(l.notify); l.notify = make(chan struct{}) }
func (l *Channel) record(r Result) {
	l.results[r.ID] = r
	l.resultOrder = append(l.resultOrder, r.ID)
	if len(l.resultOrder) > 64 {
		delete(l.results, l.resultOrder[0])
		l.resultOrder = l.resultOrder[1:]
	}
	l.signal()
}
func (l *Channel) expire() {
	now := l.now()
	out := l.pending[:0]
	for _, c := range l.pending {
		if now.Sub(c.created) >= ttl {
			l.record(Result{c.ID, false, "Команда просрочена"})
		} else {
			out = append(out, c)
		}
	}
	l.pending = out
	for id, c := range l.inflight {
		if now.Sub(c.created) >= ttl {
			delete(l.inflight, id)
			l.record(Result{id, false, "Chrome не подтвердил команду"})
		}
	}
}
func (l *Channel) online() bool {
	var b bool
	_ = json.Unmarshal(l.state["connected"], &b)
	limit := 8 * time.Second
	if len(l.inflight) > 0 {
		limit = ttl
	}
	return b && !l.last.IsZero() && l.now().Sub(l.last) < limit
}
func parse(raw json.RawMessage, v any) error {
	if len(raw) == 0 {
		return errors.New("missing value")
	}
	d := json.NewDecoder(strings.NewReader(string(raw)))
	d.DisallowUnknownFields()
	if err := d.Decode(v); err != nil {
		return err
	}
	if d.Decode(new(any)) != io.EOF {
		return errors.New("extra value")
	}
	return nil
}
func null(raw json.RawMessage) bool { return len(raw) == 0 || string(raw) == "null" }
func validate(action string, v json.RawMessage) (json.RawMessage, error) {
	switch action {
	case "refresh_favorites":
        if null(v) { return json.RawMessage("null"),nil }
        var refresh struct { Revision string `json:"revision"`; Cursor *string `json:"cursor"` }
        if parse(v,&refresh)!=nil || !revision.MatchString(refresh.Revision) || refresh.Cursor!=nil && !cursor.MatchString(*refresh.Cursor) {
            return nil, errors.New("invalid favorites refresh")
        }
	case "favorites_page":
		var p PageRequest
		if parse(v, &p) != nil || !cursor.MatchString(p.Cursor) || !revision.MatchString(p.Revision) {
			return nil, errors.New("invalid page cursor or revision")
		}
	case "select_favorite":
		var p Selection
		if parse(v, &p) != nil || !identifier.MatchString(p.ID) || !revision.MatchString(p.Revision) {
			return nil, errors.New("invalid favorite ID or revision")
		}
	case "select_track":
		var s string
		if parse(v, &s) != nil || !identifier.MatchString(s) {
			return nil, errors.New("invalid track ID")
		}
	case "volume":
		var n float64
		if null(v) || parse(v, &n) != nil || n < 0 || n > 100 {
			return nil, errors.New("invalid volume")
		}
	case "seek":
		var n float64
		if null(v) || parse(v, &n) != nil || n < 0 || n > 86400 {
			return nil, errors.New("invalid seek")
		}
	case "repeat":
		var s string
		if parse(v, &s) != nil || (s != "none" && s != "all" && s != "one") {
			return nil, errors.New("invalid repeat")
		}
	case "play", "pause", "toggle", "next", "previous", "refresh_queue", "show_lyrics":
		if !null(v) {
			return nil, errors.New("unexpected value")
		}
		return json.RawMessage("null"), nil
	default:
		return nil, errors.New("unknown command")
	}
	return append(json.RawMessage(nil), v...), nil
}
func validPage(p Page) bool {
	if p.Source != "favorites" || !revision.MatchString(p.Revision) || p.Items == nil || len(p.Items) > maxPage {
		return false
	}
	if p.NextCursor != nil && !cursor.MatchString(*p.NextCursor) {
		return false
	}
	seen := map[string]bool{}
	for _, t := range p.Items {
		if !identifier.MatchString(t.ID) || seen[t.ID] || len(t.Title) > 512 || len(t.Artist) > 512 || len(t.Cover) > 1024 {
			return false
		}
		seen[t.ID] = true
	}
	return true
}
func checkState(s State) error {
	if s == nil {
		return errors.New("missing state")
	}
	var connected bool
	if raw, ok := s["connected"]; !ok || null(raw) || json.Unmarshal(raw, &connected) != nil {
		return errors.New("invalid connected flag")
	}
	if raw, ok := s["favorites"]; ok && !null(raw) {
		var p Page
		if parse(raw, &p) != nil || !validPage(p) {
			return errors.New("invalid favorites page")
		}
	}
	if !connected {
		delete(s, "favorites")
	}
	return nil
}

type Status struct {
 Online bool `json:"online"`
 State State `json:"state"`
 Result *Result `json:"result"`
 Pending int `json:"pending"`
 AckWait bool `json:"ack_wait"`
}

func (l *Channel) snapshot(wait string) Status {
 l.expire()
 s:=l.state
 if !l.online() {
  s=State{}
  if v:=l.state["error"]; v!=nil { s["error"]=v }
 }
 if wait=="" && len(l.resultOrder)>0 { wait=l.resultOrder[len(l.resultOrder)-1] }
 out:=Status{Online:l.online(), State:s, Pending:len(l.pending)+len(l.inflight), AckWait:true}
 if r,ok:=l.results[wait];ok {out.Result=&r}
 return out
}

func (l *Channel) Status(ctx context.Context, wait string) Status {
 l.mu.Lock()
 defer l.mu.Unlock()
 out:=l.snapshot(wait)
 if wait=="" || out.Result!=nil || out.Pending==0 {return out}
 timer:=time.NewTimer(750*time.Millisecond)
 defer timer.Stop()
 for out.Result==nil && out.Pending>0 {
  ch:=l.notify
  l.mu.Unlock()
  done:=false
  select {case <-ctx.Done():done=true; case <-timer.C:done=true; case <-ch:}
  l.mu.Lock()
  out=l.snapshot(wait)
  if done {break}
 }
 return out
}

func (l *Channel) Submit(action string, raw json.RawMessage) (string,error) {
 isFavorite:=action=="refresh_favorites" || action=="select_favorite" || action=="favorites_page"
 if isFavorite!=l.favorites {return "",errors.New("Команда другого адаптера")}
 v,e:=validate(action,raw); if e!=nil{return "",e}
 l.mu.Lock()
 defer l.mu.Unlock()
 l.expire()
 if !l.online(){return "",errors.New("Яндекс Музыка не подключена")}
 if len(l.inflight)+len(l.pending)>=maxPending{return "",errors.New("Очередь заполнена")}
 if action=="select_favorite" || action=="favorites_page" {
  var p Page
  if parse(l.state["favorites"],&p)!=nil || !validPage(p) {return "",errors.New("Обнови избранное")}
  if action=="favorites_page" {
   var req PageRequest
   _=parse(v,&req)
   if p.NextCursor==nil || *p.NextCursor!=req.Cursor || p.Revision!=req.Revision{return "",errors.New("Страница изменилась")}
  }else{
   var req Selection
   _=parse(v,&req)
   if p.Revision!=req.Revision{return "",errors.New("Список изменился")}
  }
 }
 id:=Token()
 l.pending=append(l.pending,Command{id,action,v,l.now()})
 l.signal()
 return id,nil
}

func (l *Channel) Poll(s State)(*Command,error) {
 if err:=checkState(s);err!=nil{return nil,err}
 l.mu.Lock()
 defer l.mu.Unlock()
 l.expire()
 connected:=string(s["connected"])=="true"
 if !connected || !l.last.IsZero() && !l.online(){
  for _,c:=range l.pending { l.record(Result{ID:c.ID,Error:"Связь прервана"}) }
  for id:=range l.inflight {l.record(Result{ID:id,Error:"Chrome не подтвердил команду"});delete(l.inflight,id)}
  l.pending=nil
 } else if _,has:=s["favorites"];!has && l.favorites {
  if p,ok:=l.state["favorites"];ok{s["favorites"]=p}
 }
 l.state=s
 l.last=l.now()
 if !connected || len(l.pending)==0 || len(l.inflight)>0{return nil,nil}
 c:=l.pending[0]
 l.pending=l.pending[1:]
 l.inflight[c.ID]=c
 return &c,nil
}

func (l *Channel) Ack(id string, success bool, msg string, s State) error {
 l.mu.Lock();defer l.mu.Unlock();l.expire()
 if _,ok:=l.inflight[id];!ok{return errors.New("Неизвестная или истёкшая команда")}
 if success {
  // The player worker attaches connected on poll, but omits it from readback on ACK.
  if s==nil {return errors.New("Нет подтверждения состояния плеера")}
  if _,ok:=s["connected"];!ok && !l.favorites{s["connected"]=json.RawMessage("true")}
  if err:=checkState(s);err!=nil{return err}
  if string(s["connected"])!="true" {success=false;msg="Плеер отключён"}
  l.state=s;l.last=l.now()
 }
 if len(msg)>300{msg=msg[:300]}
 delete(l.inflight,id)
 l.record(Result{id,success,msg})
 return nil
}
