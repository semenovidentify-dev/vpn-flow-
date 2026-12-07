package main

import (
	"context"
	"errors"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"
)

func TestDisplay(t *testing.T) {
	var calls []string
	h := handler("127.0.0.1:1234", "token", "fake-key", func(_ context.Context, a string) error {
		calls = append(calls, a)
		if a == "on" {
			return errors.New("test failure")
		}
		return nil
	}, func() {})
	request := func(method, path, origin, token, body, host string) *httptest.ResponseRecorder {
		r := httptest.NewRequest(method, "http://127.0.0.1:1234"+path, strings.NewReader(body))
		r.Host = host
		r.Header.Set("Origin", origin)
		r.Header.Set("X-Home-Flow", token)
		w := httptest.NewRecorder()
		h.ServeHTTP(w, r)
		return w
	}
	origin := "http://127.0.0.1:1234"
	host := "127.0.0.1:1234"
	for _, tc := range []struct {
		body, origin, token, host string
		code                      int
	}{{`{"action":"off"}`, origin, "token", host, 200}, {`{"action":"on"}`, origin, "token", host, 500}, {`{"action":"shutdown"}`, origin, "token", host, 400}, {`{"action":"off","shell":"bad"}`, origin, "token", host, 400}, {`{"action":"off"}`, "https://example.com", "token", host, 403}, {`{"action":"off"}`, origin, "bad", host, 403}, {`{"action":"off"}`, origin, "token", "evil.example", 403}} {
		if w := request(http.MethodPost, "/display", tc.origin, tc.token, tc.body, tc.host); w.Code != tc.code {
			t.Fatalf("got %d expected %d", w.Code, tc.code)
		}
	}
	if strings.Join(calls, ",") != "off,on" {
		t.Fatal(calls)
	}
	w := request("GET", "/", "", "", "", host)
	if w.Code != 200 || !strings.Contains(w.Body.String(), `const TEST_KEY="fake-key";`) || !strings.Contains(w.Body.String(), `const LOCAL_TOKEN="token";`) {
		t.Fatal("wrong HTML")
	}
	if w.Header().Get("Cache-Control") != "no-store" {
		t.Fatal("cache")
	}
}

func TestToolEndpointAuth(t *testing.T) {
	h := handler("127.0.0.1:1234", "token", "fake-key", func(context.Context, string) error { return nil }, func() {})
	for _, tc := range []struct {
		path, origin, token, body string
		code                      int
		want                      string
	}{{"/tool", "http://127.0.0.1:1234", "token", `{"name":"local_time","args":{}}`, 200, `"ok":true`}, {"/tool", "https://evil.example", "token", `{"name":"local_time"}`, 403, "Forbidden"}, {"/tool", "http://127.0.0.1:1234", "bad", `{"name":"local_time"}`, 403, "Forbidden"}, {"/music_pair", "http://127.0.0.1:1234", "bad", `{"code":"test"}`, 403, "Forbidden"}, {"/tool", "http://127.0.0.1:1234", "token", `{"name":"shell"}`, 200, `"ok":false`}} {
		r := httptest.NewRequest("POST", "http://127.0.0.1:1234"+tc.path, strings.NewReader(tc.body))
		r.Header.Set("Origin", tc.origin)
		r.Header.Set("X-Home-Flow", tc.token)
		w := httptest.NewRecorder()
		h.ServeHTTP(w, r)
		if w.Code != tc.code || !strings.Contains(w.Body.String(), tc.want) {
			t.Fatalf("unexpected result %d %s", w.Code, w.Body.String())
		}
	}
}

func TestUnifiedDisplayEndpoint(t *testing.T){
 var got []string
 h:=handler("127.0.0.1:1234","token","fake",func(_ context.Context,a string)error{got=append(got,a);return nil},func(){})
 for _,body:=range []string{`{"name":"display","args":{"action":"off"}}`,`{"name":"display","args":{"action":"on"}}`,`{"name":"display","args":{"action":"brightness"}}`,`{"name":"display","args":{"action":"off","shell":"bad"}}`}{
  r:=httptest.NewRequest("POST","http://127.0.0.1:1234/tool",strings.NewReader(body));r.Header.Set("Origin","http://127.0.0.1:1234");r.Header.Set("X-Home-Flow","token")
  w:=httptest.NewRecorder();h.ServeHTTP(w,r)
  if w.Code!=200{t.Fatal(w.Code)}
 }
 if strings.Join(got,",")!="off,on"{t.Fatal(got)}
}


func TestCancelledQueuedDisplayDoesNotRun(t *testing.T) {
	entered := make(chan struct{})
	release := make(chan struct{})
	defer close(release)
	calls := make(chan string, 8)
	h := handler("127.0.0.1:1234", "token", "fake", func(_ context.Context, a string) error {
		calls <- a
		if a == "off" {
			close(entered)
			<-release
		}
		return nil
	}, func() {})
	request := func(ctx context.Context, path, body string) *httptest.ResponseRecorder {
		r := httptest.NewRequest("POST", "http://127.0.0.1:1234"+path, strings.NewReader(body)).WithContext(ctx)
		r.Header.Set("Origin", "http://127.0.0.1:1234")
		r.Header.Set("X-Home-Flow", "token")
		w := httptest.NewRecorder()
		h.ServeHTTP(w, r)
		return w
	}
	go request(context.Background(), "/display", `{"action":"off"}`)
	select {
	case <-entered:
	case <-time.After(2 * time.Second):
		t.Fatal("first command did not start")
	}
	for _, c := range []struct{ path, body string }{
		{"/display", `{"action":"on"}`},
		{"/tool", `{"name":"display","args":{"action":"on"}}`},
		{"/tool", `{"name":"browser","args":{"action":"scroll"}}`},
	} {
		ctx, cancel := context.WithCancel(context.Background())
		done := make(chan *httptest.ResponseRecorder, 1)
		go func() { done <- request(ctx, c.path, c.body) }()
		cancel()
		select {
		case w := <-done:
			if !strings.Contains(w.Body.String(), `"ok":false`) {
				t.Fatalf("%s: expected refusal, got %d %s", c.path, w.Code, w.Body.String())
			}
		case <-time.After(time.Second):
			t.Fatalf("%s: cancelled request blocked behind previous command", c.path)
		}
	}
	if len(calls) != 1 || <-calls != "off" {
		t.Fatal("unexpected execution")
	}
}
