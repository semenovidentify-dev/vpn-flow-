package main

import (
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestPrivateVoiceImport(t *testing.T) {
	dir := t.TempDir()
	root := filepath.Join(dir, "Voice-v1")
	if err:=os.MkdirAll(filepath.Join(root,"packs","test"),0700); err!=nil { t.Fatal(err) }
	if err:=os.WriteFile(filepath.Join(root,"catalog.json"),[]byte("{}"),0600); err!=nil { t.Fatal(err) }
	clip := filepath.Join(root,"packs","test","test.wav")
	if err:=os.WriteFile(clip,[]byte("RIFF0000WAVE"+strings.Repeat("x",40)),0600); err!=nil { t.Fatal(err) }
	if err:=os.Symlink(filepath.Dir(clip),filepath.Join(root,"packs","alias")); err!=nil { t.Fatal(err) }
	const host="127.0.0.1:8766"
	const local="127.0.0.1:1234"
	h:=handlerWithCore(&homeCore{stateDir:dir},host,"fixture","",nil,func(){},nil)
	for _,tc:=range []struct{path,peer,key string; want int}{
		{"catalog.json",local,"fixture",200},
		{"catalog.json",local,"",403},
		{"catalog.json","192.168.10.2:1234","fixture",403},
		{"../config",local,"fixture",400},
		{"packs/test/test.wav",local,"fixture",200},
		{"packs/alias/test.wav",local,"fixture",404},
		{"packs/../test.wav",local,"fixture",400},
	}{
		r:=httptest.NewRequest("POST","/voice_import",strings.NewReader(`{"name":"`+tc.path+`"}`))
		r.Host=host
		r.RemoteAddr=tc.peer
		r.Header.Set("Origin","http://"+host)
		r.Header.Set("X-Home-Flow",tc.key)
		w:=httptest.NewRecorder()
		h.ServeHTTP(w,r)
		if w.Code!=tc.want {t.Fatalf("import %q: %d",tc.path,w.Code)}
	}
}
