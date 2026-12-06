package main

import (
	"context"
	"encoding/json"
	"encoding/xml"
	"errors"
	"fmt"
	"html"
	"io"
 "math"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"regexp"
	"strings"
	"sync"
	"time"
	"unicode/utf8"
)

type object = map[string]any

func ok(v object) object     { v["ok"] = true; return v }
func failure(e error) object { return object{"ok": false, "error": e.Error()} }
func short(s string, n int) string {
	r := []rune(strings.TrimSpace(s))
	if len(r) > n {
		return string(r[:n])
	}
	return string(r)
}

var webClient = &http.Client{Timeout: 5 * time.Second, CheckRedirect: func(r *http.Request, via []*http.Request) error {
	if len(via) > 3 || r.URL.Scheme != "https" {
		return errors.New("переадресация отклонена")
	}
	switch r.URL.Hostname() {
	case "www.bing.com", "bing.com", "news.google.com", "html.duckduckgo.com", "duckduckgo.com", "api.open-meteo.com", "geocoding-api.open-meteo.com":
		return nil
	}
	return errors.New("неразрешённый источник")
}}

func fetchExternal(ctx context.Context, u string) ([]byte, error) {
	r, e := http.NewRequestWithContext(ctx, "GET", u, nil)
	if e != nil {
		return nil, e
	}
	r.Header.Set("User-Agent", "HomeFlow/0.0.9 (personal assistant)")
	r.Header.Set("Accept", "application/json, application/rss+xml, text/html, */*")
	res, e := webClient.Do(r)
	if e != nil {
		return nil, errors.New("источник недоступен")
	}
	defer res.Body.Close()
	if res.StatusCode != 200 {
		return nil, fmt.Errorf("источник вернул HTTP %d", res.StatusCode)
	}
	return io.ReadAll(io.LimitReader(res.Body, 2<<20))
}

var tags = regexp.MustCompile(`<[^>]*>`)

func plain(s string) string {
	return strings.Join(strings.Fields(html.UnescapeString(tags.ReplaceAllString(s, " "))), " ")
}

type result struct {
	Title   string `json:"title"`
	URL     string `json:"url"`
	Snippet string `json:"snippet,omitempty"`
	Date    string `json:"date,omitempty"`
	Source  string `json:"source,omitempty"`
}

func safeURL(raw string) string {
	u, e := url.Parse(html.UnescapeString(strings.TrimSpace(raw)))
	if e != nil {
		return ""
	}
	if u.Hostname() == "duckduckgo.com" || u.Hostname() == "html.duckduckgo.com" {
		if d := u.Query().Get("uddg"); d != "" {
			u, e = url.Parse(d)
			if e != nil {
				return ""
			}
		}
	}
	if (u.Scheme != "https" && u.Scheme != "http") || u.Hostname() == "" || u.User != nil {
		return ""
	}
	return u.String()
}
func parseRSS(data []byte) []result {
	var f struct {
		Items []struct {
			Title       string `xml:"title"`
			Link        string `xml:"link"`
			Description string `xml:"description"`
			Date        string `xml:"pubDate"`
			Source      string `xml:"source"`
		} `xml:"channel>item"`
	}
	if xml.Unmarshal(data, &f) != nil {
		return nil
	}
	out := []result{}
	for _, it := range f.Items {
		u := safeURL(it.Link)
		if u == "" || strings.TrimSpace(it.Title) == "" {
			continue
		}
		out = append(out, result{short(plain(it.Title), 250), u, short(plain(it.Description), 450), short(it.Date, 80), short(plain(it.Source), 120)})
		if len(out) >= 6 {
			break
		}
	}
	return out
}

var links = regexp.MustCompile(`(?is)<a\b[^>]*class=["'][^"']*\bresult__a\b[^"']*["'][^>]*href=["']([^"']+)["'][^>]*>(.*?)</a>`)
var linksAlt = regexp.MustCompile(`(?is)<a\b[^>]*href=["']([^"']+)["'][^>]*class=["'][^"']*\bresult__a\b[^"']*["'][^>]*>(.*?)</a>`)
var snippets = regexp.MustCompile(`(?is)<(?:a|div)\b[^>]*class=["'][^"']*\bresult__snippet\b[^"']*["'][^>]*>(.*?)</(?:a|div)>`)

func parseDDG(data []byte) []result {
	s := string(data)
	m := links.FindAllStringSubmatchIndex(s, 8)
	if len(m) == 0 {
		m = linksAlt.FindAllStringSubmatchIndex(s, 8)
	}
	out := []result{}
	for i, x := range m {
		raw := s[x[2]:x[3]]
		if strings.HasPrefix(raw, "//") {
			raw = "https:" + raw
		}
		u := safeURL(raw)
		title := short(plain(s[x[4]:x[5]]), 250)
		if u == "" || title == "" {
			continue
		}
		end := len(s)
		if i+1 < len(m) {
			end = m[i+1][0]
		}
		sn := ""
		if p := snippets.FindStringSubmatch(s[x[1]:end]); len(p) > 1 {
			sn = short(plain(p[1]), 450)
		}
		out = append(out, result{Title: title, URL: u, Snippet: sn})
		if len(out) >= 6 {
			break
		}
	}
	return out
}
func searchWeb(ctx context.Context, q, mode string) object {
	q = short(q, 300)
	if q == "" {
		return failure(errors.New("пустой запрос"))
	}
	if a := tavilySearch(ctx,q,mode); len(a)>0 { return ok(object{"provider":"Tavily keyless","query":q,"results":a,"note":"Публичные поисковые выдержки; проверь даты и источники"}) }
	if mode == "news" {
		u := "https://news.google.com/rss/search?" + url.Values{"q": {q}, "hl": {"ru"}, "gl": {"RU"}, "ceid": {"RU:ru"}}.Encode()
		if b, e := fetchExternal(ctx, u); e == nil {
			if a := parseRSS(b); len(a) > 0 {
				return ok(object{"provider": "Google News RSS", "query": q, "results": a, "note": "Заголовки и даты публикаций, не полный текст статей"})
			}
		}
		return failure(errors.New("новостная лента недоступна или ничего не найдено"))
	}
	u := "https://www.bing.com/search?" + url.Values{"q": {q}, "format": {"rss"}, "setlang": {"ru"}}.Encode()
	if b, e := fetchExternal(ctx, u); e == nil {
		if a := parseRSS(b); len(a) > 0 {
			return ok(object{"provider": "Bing RSS (экспериментально)", "query": q, "results": a, "note": "Поисковые сниппеты, не полные страницы; проверь даты и источники"})
		}
	}
	u = "https://html.duckduckgo.com/html/?" + url.Values{"q": {q}, "kl": {"ru-ru"}}.Encode()
	if b, e := fetchExternal(ctx, u); e == nil {
		if a := parseDDG(b); len(a) > 0 {
			return ok(object{"provider": "DuckDuckGo HTML (экспериментально)", "query": q, "results": a, "note": "Поисковые сниппеты, не полные страницы"})
		}
	}
	return failure(errors.New("поиск недоступен или нет результатов; не выдумывай ответ"))
}
func weather(ctx context.Context, city string) object {
	city = short(city, 80)
	if city == "" {
		city = "Ижевск"
	}
	lat, lon, tz, name := 56.8527, 53.2115, "Europe/Samara", "Ижевск"
	if !strings.EqualFold(city, "Ижевск") && !strings.EqualFold(city, "Izhevsk") {
		u := "https://geocoding-api.open-meteo.com/v1/search?" + url.Values{"name": {city}, "count": {"1"}, "language": {"ru"}, "format": {"json"}}.Encode()
		b, e := fetchExternal(ctx, u)
		if e != nil {
			return failure(e)
		}
		var geo struct {
			Results []struct {
				Name      string
				Country   string
				Latitude  float64
				Longitude float64
				Timezone  string
			}
		}
		if json.Unmarshal(b, &geo) != nil || len(geo.Results) == 0 {
			return failure(errors.New("город не найден"))
		}
		g := geo.Results[0]
		lat, lon, tz, name = g.Latitude, g.Longitude, g.Timezone, g.Name+", "+g.Country
		if tz == "" {
			tz = "auto"
		}
	}
	u := "https://api.open-meteo.com/v1/forecast?" + url.Values{"latitude": {fmt.Sprint(lat)}, "longitude": {fmt.Sprint(lon)}, "timezone": {tz}, "current": {"temperature_2m,apparent_temperature,weather_code,wind_speed_10m"}, "daily": {"weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,wind_speed_10m_max,sunrise,sunset"}, "forecast_days": {"7"}, "past_days": {"3"}, "hourly": {"temperature_2m"}}.Encode()
	b, e := fetchExternal(ctx, u)
	if e != nil {
		return failure(e)
	}
	var v object
	if json.Unmarshal(b, &v) != nil || v["daily"] == nil {
		return failure(errors.New("прогноз не получен"))
	}
	comparison := compareWeather(v)
 delete(v,"hourly")
 delete(v,"hourly_units")
 return ok(object{"provider": "Open-Meteo", "city": name, "forecast": v,"same_hour_comparison":comparison,"note":"Прошлые дни — архивные модельные данные, не измерения конкретной метеостанции. Сравнение по одному часу местного времени."})
}

type note struct {
	Text    string `json:"text"`
	Created string `json:"created"`
}
type memoryStore struct {
	path string
	mu   sync.Mutex
}

func (m *memoryStore) load() ([]note, error) {
	b, e := os.ReadFile(m.path)
	if os.IsNotExist(e) {
		return []note{}, nil
	}
	if e != nil {
		return nil, e
	}
	if len(b) > 1<<20 {
		return nil, errors.New("файл памяти слишком большой")
	}
	var a []note
	if e = json.Unmarshal(b, &a); e != nil {
		return nil, errors.New("файл памяти повреждён; не перезаписываю")
	}
	return a, nil
}
func (m *memoryStore) save(text string) object {
	text = strings.TrimSpace(text)
	if text == "" || utf8.RuneCountInString(text) > 1000 {
		return failure(errors.New("запись должна содержать 1–1000 символов"))
	}
	m.mu.Lock()
	defer m.mu.Unlock()
	a, e := m.load()
	if e != nil {
		return failure(e)
	}
	for _, n := range a {
		if n.Text == text {
			return ok(object{"saved": false, "note": "Такая запись уже есть"})
		}
	}
	if len(a) >= 500 {
		return failure(errors.New("лимит 500 записей"))
	}
	a = append(a, note{text, time.Now().Format(time.RFC3339)})
	b, e := json.MarshalIndent(a, "", "  ")
	if e != nil {
		return failure(e)
	}
	if e = os.MkdirAll(filepath.Dir(m.path), 0700); e != nil {
		return failure(e)
	}
	f, e := os.CreateTemp(filepath.Dir(m.path), ".memory-*")
	if e != nil {
		return failure(e)
	}
	defer os.Remove(f.Name())
	if _, e = f.Write(b); e != nil {
		f.Close()
		return failure(e)
	}
	if e = f.Close(); e != nil {
		return failure(e)
	}
	if e = os.Rename(f.Name(), m.path); e != nil {
		return failure(e)
	}
	return ok(object{"saved": true, "count": len(a)})
}
func (m *memoryStore) recall(q string) object {
	m.mu.Lock()
	defer m.mu.Unlock()
	a, e := m.load()
	if e != nil {
		return failure(e)
	}
	words := strings.Fields(strings.ToLower(q))
	out := []note{}
	for i := len(a) - 1; i >= 0; i-- {
		match := len(words) == 0
		for _, w := range words {
			if utf8.RuneCountInString(w) >= 3 && strings.Contains(strings.ToLower(a[i].Text), w) {
				match = true
				break
			}
		}
		if match {
			out = append(out, a[i])
		}
		if len(out) >= 12 {
			break
		}
	}
	return ok(object{"notes": out, "total": len(a), "note": "Только записи, явно сохранённые в Home Flow"})
}
func defaultMemory() *memoryStore {
	home, _ := os.UserHomeDir()
	return &memoryStore{path: filepath.Join(home, "Library", "Application Support", "Home Flow", "memory.json")}
}
func extraTool(ctx context.Context, m *memoryStore, name string, args map[string]string) object {
	switch name {
	case "profile_get":
		return m.profile("get", "", "")
	case "profile_set":
		return m.profile("set", args["field"], args["value"])
	case "local_time":
		now := time.Now()
		return ok(object{"time": now.Format(time.RFC3339), "weekday": now.Weekday().String(), "timezone": now.Location().String()})
	case "weather":
		return weather(ctx, args["city"])
	case "web_search":
		return searchWeb(ctx, args["query"], args["mode"])
	case "remember":
		return m.save(args["text"])
	case "recall":
		return m.recall(args["query"])
	default:
		return failure(errors.New("неизвестный инструмент"))
	}
}

// Compare the most recent full hourly slot with yesterday at the same local hour.
func compareWeather(v object) object {
 current, _ := v["current"].(map[string]any)
 ts,_ := current["time"].(string)
 now,e:=time.Parse("2006-01-02T15:04",ts);if e!=nil{return nil}
 now=now.Truncate(time.Hour); yesterday:=now.AddDate(0,0,-1)
 h,_:=v["hourly"].(map[string]any); times,_:=h["time"].([]any); temps,_:=h["temperature_2m"].([]any)
 var a,b float64; var foundA,foundB bool
 for i,t:=range times{if i>=len(temps){break};temp,ok:=temps[i].(float64);if !ok{continue};if t==now.Format("2006-01-02T15:04"){a=temp;foundA=true};if t==yesterday.Format("2006-01-02T15:04"){b=temp;foundB=true}}
 if !foundA||!foundB{return nil};return object{"today_time":now.Format("2006-01-02T15:04"),"yesterday_time":yesterday.Format("2006-01-02T15:04"),"today_c":a,"yesterday_c":b,"difference_c":math.Round((a-b)*10)/10}
}
