package main

import (
	"context"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestMemory(t *testing.T) {
	m := &memoryStore{path: filepath.Join(t.TempDir(), "memory.json")}
	if m.save("проект Home Flow")["ok"] != true {
		t.Fatal("save failed")
	}
	if m.save("проект Home Flow")["saved"] != false {
		t.Fatal("duplicate")
	}
	m2 := &memoryStore{path: m.path}
	r := m2.recall("проект")
	if r["ok"] != true || len(r["notes"].([]note)) != 1 {
		t.Fatal(r)
	}
	if len(m2.recall("другое")["notes"].([]note)) != 0 {
		t.Fatal("unexpected result")
	}
	info, e := os.Stat(m.path)
	if e != nil || info.Mode().Perm() != 0600 {
		t.Fatal("file permissions")
	}
	os.WriteFile(m.path, []byte("broken"), 0600)
	if m2.save("не затирать")["ok"] != false {
		t.Fatal("corrupt data overwritten")
	}
}
func TestSearchParsing(t *testing.T) {
	a := parseRSS([]byte(`<rss><channel><item><title>A &amp; B</title><link>https://example.org/a</link><description><![CDATA[<b>test</b>]]></description><pubDate>Sun, 06 Dec 2026 10:00:00 GMT</pubDate></item><item><title>bad</title><link>javascript:alert(1)</link></item></channel></rss>`))
	if len(a) != 1 || a[0].Title != "A & B" || a[0].Snippet != "test" {
		t.Fatal(a)
	}
	b := parseDDG([]byte(`<a class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.org%2Fa">Title</a><a class="result__snippet">text <b>here</b></a>`))
	if len(b) != 1 || b[0].URL != "https://example.org/a" || !strings.Contains(b[0].Snippet, "text here") {
		t.Fatal(b)
	}
}
func TestExtraTool(t *testing.T) {
	m := &memoryStore{path: filepath.Join(t.TempDir(), "m.json")}
	if extraTool(context.Background(), m, "local_time", nil)["ok"] != true {
		t.Fatal("clock")
	}
	if extraTool(context.Background(), m, "exec", nil)["ok"] != false {
		t.Fatal("unknown tool")
	}
}

func TestPastWeather(t *testing.T) {
 v:=object{"current":map[string]any{"time":"2026-12-06T09:15"},"hourly":map[string]any{"time":[]any{"2026-12-05T09:00","2026-12-06T09:00"},"temperature_2m":[]any{-5.0,-2.0}}}
 c:=compareWeather(v);if c["difference_c"]!=3.0{t.Fatal(c)}
 v["hourly"]=map[string]any{"time":[]any{"2026-12-06T09:00"},"temperature_2m":[]any{-2.0}};if compareWeather(v)!=nil{t.Fatal("missing yesterday")}
}
func TestTavilyParsing(t *testing.T){
 a:=parseTavily([]byte(`{"results":[{"title":"New","url":"https://example.org","content":"source excerpt","published_date":"2026-12-06"},{"title":"Bad","url":"javascript:bad"}]}`));if len(a)!=1||a[0].Snippet!="source excerpt"||a[0].Date!="2026-12-06"{t.Fatal(a)}
}
