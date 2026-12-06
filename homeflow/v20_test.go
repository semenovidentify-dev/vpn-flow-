package main
import (
 "net/http/httptest"
 "strings"
 "testing"
 "time"
)
func TestV20DiagnosticLifecycle(t *testing.T){
 d:=&diagnosticSession{}
 id:=d.begin();if len(id)!=32{t.Fatal("missing id")}
 if d.mark("wrong","ready")||d.mark(id,"press"){t.Fatal("invalid diagnostic event")}
 if !d.mark(id,"ready")||!d.mark(id,"press"){t.Fatal("test not confirmed")}
 a,b:=d.status(id);if !a||!b{t.Fatal("status")}
 r:=httptest.NewRequest("GET","http://127.0.0.1:8766/diagnostic?id="+id,nil);w:=httptest.NewRecorder();d.page(w,r)
 if w.Code!=200||!strings.Contains(w.Body.String(),"Home Flow Test Button"){t.Fatal("test page")}
 d.until=time.Now().Add(-time.Second)
 if d.mark(id,"ready"){t.Fatal("expired id")}
}
func TestV20ReadAloudLabels(t *testing.T){
 for _,s:=range []string{"Read aloud","read_aloud","read-aloud","Прочитать вслух","Озвучить ответ","Прочесть вслух","Read response aloud"}{if !isReadAloudLabel(s){t.Fatal(s)}}
 for _,s:=range []string{"Stop read aloud","Отправить","Остановить чтение вслух","Копировать"}{if isReadAloudLabel(s){t.Fatal(s)}}
}
func TestV20DiagnosticEventOrigin(t *testing.T){
 d:=&diagnosticSession{};id:=d.begin()
 for _,origin:=range []string{"http://evil.example",""}{
  r:=httptest.NewRequest("POST","http://127.0.0.1:8766/diagnostic_event",strings.NewReader("{\"id\":\""+id+"\",\"event\":\"ready\"}"));r.Header.Set("Origin",origin)
  w:=httptest.NewRecorder();d.event(w,r,"127.0.0.1:8766");if w.Code!=403{t.Fatal(w.Code)}
 }
}
