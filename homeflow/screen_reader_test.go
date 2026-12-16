package main

import (
	"context"
	"net/http/httptest"
	"os/exec"
	"strings"
	"testing"
)

func TestReaderMatches(t *testing.T) {
	for _, tt := range []struct {
		l, q string
		want bool
	}{
		{"Открыть ЕЩЁ…", "еще", true}, {"Read-aloud button", "read aloud", true}, {"Arrange", "ange", true}, {"CTRL", "ctrl", true}, {"Open", "save", false}, {"abc", "---", false},
	} {
		if controlMatches(tt.l, tt.q) != tt.want {
			t.Fatal(tt)
		}
	}
	s := &screenStore{}
	for _, q := range []string{"", "_", "\nSend", "\u202eRead", strings.Repeat("x", 130)} {
		if s.findControl(context.Background(), q)["ok"] != false {
			t.Fatal(q)
		}
	}
	for _, v := range []string{"Stop read aloud", "Read aloud and delete", "Остановить чтение", "Перестать читать вслух", "read_aloud__stop"} {
		if isReadAloudLabel(v) {
			t.Fatal(v)
		}
	}
	if !stopAloudLabel("Stop reading aloud") || !responseMenuLabel("Ещё…") || !responseSibling("Good response") || responseSibling("Copy") {
		t.Fatal("menu filter")
	}
	if playbackResult("unknown")["ok"] == true || playbackResult("already_playing")["status"] != "already_playing" {
		t.Fatal("invalid receipt")
	}
}
func TestReaderLocalOnly(t *testing.T) {
	h := handler("127.0.0.1:1234", "token", "fake", func(context.Context, string) error { return nil }, func() {})
	for _, path := range []string{"/window_text", "/screen_press", "/tool"} {
		req := httptest.NewRequest("POST", "http://127.0.0.1:1234"+path, strings.NewReader("{}"))
		req.Header.Set("Origin", "http://127.0.0.1:1234")
		w := httptest.NewRecorder()
		h.ServeHTTP(w, req)
		if w.Code != 403 {
			t.Fatal(path, w.Code)
		}
	}
	s := &screenStore{}
	for _, action := range []string{"local_text", "window_text", "press", "execute"} {
		if s.command(context.Background(), map[string]string{"action": action})["ok"] != false {
			t.Fatal(action)
		}
	}
	ctx, cancel := context.WithCancel(context.Background())
	cancel()
	if s.localWindowText(ctx)["ok"] != false || s.readResponse(ctx)["ok"] != false {
		t.Fatal("cancelled")
	}
}
func TestReaderTextBounds(t *testing.T) {
	for _, role := range []string{"AXTextArea", "AXSecureTextField", "AXTextField", "AXComboBox"} {
		if !skipTextSubtree(role, "") {
			t.Fatal(role)
		}
	}
	if !skipTextSubtree("AXGroup", "AXSecureTextField") || skipTextSubtree("AXStaticText", "") {
		t.Fatal("subtree")
	}
	r := localReading{}
	r.appendText(" alpha ")
	r.appendText("alpha")
	r.appendText("abc\u202edef")
	if len(r.lines) != 2 || r.lines[0] != "alpha" || r.lines[1] != "abc def" {
		t.Fatal(r)
	}
	if r.appendText(strings.Repeat("й", 8000)) || !r.partial || len([]rune(strings.Join(r.lines, "\n"))) > 6000 {
		t.Fatal("overflow")
	}
}
func TestReaderLastTurnMenu(t *testing.T) {
	if _, e := exec.LookPath("node"); e != nil {
		t.Skip("Node required")
	}
	runner := `
const vm=require('node:vm'),a=require('node:assert/strict');
let count=0,toggles=0,stamp='',origin='https://chatgpt.com',on=false;
const button=(label,cb)=>({getAttribute:k=>k==='aria-label'?label:k==='aria-controls'?'m':null,getClientRects:()=>[1],click:cb,disabled:false});
const trigger=button('More actions',()=>{toggles++});
const read=button('Прочитать вслух',()=>{count++});
const stop=button('Stop reading aloud',()=>{throw Error('must not toggle')});
let bs=[trigger],items=[read];
const turn={querySelectorAll:()=>bs,setAttribute:(k,v)=>stamp=v,getAttribute:()=>stamp,removeAttribute:()=>stamp='',contains:()=>false};
const menu={...button('',()=>{}),id:'m',querySelectorAll:()=>items};
const document={querySelectorAll:x=>x.includes('assistant')?[{closest:()=>{throw Error('earlier turn')}},{closest:()=>turn}]:[menu]};
const run=m=>vm.runInNewContext(process.argv[1].replace("mode='FIRST'","mode='"+m+"'"),{document,location:{origin}});
a.equal(run('FIRST'),'menu_opened');a.equal(toggles,1);
a.equal(run('MENU'),'press_accepted');a.equal(count,1);a.equal(toggles,1);
bs=[stop];a.equal(run('VERIFY'),'playing_observed');a.equal(run('FIRST'),'already_playing');
bs=[trigger];stamp='other';a.equal(run('MENU'),'changed');
bs=[read,button('Read aloud',()=>count++)];a.equal(run('FIRST'),'ambiguous');
bs=[button('Read aloud and send',()=>count++)];a.equal(run('FIRST'),'missing_button');
bs=[trigger];a.equal(run('FIRST'),'menu_opened');menu.id='unrelated';a.equal(run('MENU'),'missing_button');
bs=[read];a.equal(run('FIRST'),'press_accepted');a.equal(count,2);a.equal(run('VERIFY'),'press_accepted');a.equal(count,2);
origin='https://example.org';a.equal(run('FIRST'),'not_chatgpt');a.equal(count,2);
`
	b, e := exec.Command("node", "-e", runner, chatGPTWebReadJS).CombinedOutput()
	if e != nil {
		t.Fatalf("%v: %s", e, b)
	}
}
