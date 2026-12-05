package main
import("testing";"encoding/json";"net/http";"net/http/httptest";"strings";"fmt")
func TestDiscoverGroups(t *testing.T){
 var u []groupDiscoveryUpdate
 if e:=json.Unmarshal([]byte(`[
 {"my_chat_member":{"chat":{"id":-1001234567890,"type":"supergroup","title":"Sales Flow"},"new_chat_member":{"status":"member"}}},
 {"my_chat_member":{"chat":{"id":-1001234567891,"type":"channel","title":"Channel"},"new_chat_member":{"status":"administrator"}}},
 {"message":{"chat":{"id":123456,"type":"private","title":"Private"},"text":"/start"}},
 {"my_chat_member":{"chat":{"id":-1001234567892,"type":"group","title":"Removed"},"new_chat_member":{"status":"member"}}},
 {"my_chat_member":{"chat":{"id":-1001234567892,"type":"group","title":"Removed"},"new_chat_member":{"status":"left"}}},
 {"message":{"chat":{"id":-1001234567893,"type":"group","title":"Other"},"text":"private body"}},
 {"message":{"chat":{"id":-1001234567894,"type":"group","title":"Second"},"text":"/start@example_bot"}}
 ]`),&u);e!=nil{t.Fatal(e)}
 v:=discoverGroups(u);if len(v)!=2||v[0].Title!="Sales Flow"||v[1].Title!="Second"{t.Fatal(v)}
}
func TestGroupDiscoveryReadOnly(t *testing.T){
 const token="123456789:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdef"
 calls:=0
 s:=httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter,r *http.Request){calls++;if r.Method!="POST"{t.Error("unexpected method")};if r.URL.Path=="/bot"+token+"/getWebhookInfo"{fmt.Fprint(w,`{"ok":true,"result":{"url":""}}`);return};if r.URL.Path!="/bot"+token+"/getUpdates"{t.Error("unexpected API call")}
 var q map[string]any;if e:=json.NewDecoder(r.Body).Decode(&q);e!=nil||len(q)!=2||q["timeout"]!=float64(0)||q["limit"]!=float64(100){t.Error(q,e)}
 fmt.Fprint(w,`{"ok":true,"result":[{"my_chat_member":{"chat":{"id":-1001234567890,"type":"supergroup","title":"Sales Flow"},"new_chat_member":{"status":"member"}}}]}`)
 }));defer s.Close()
 a:=&App{dir:t.TempDir(),key:"secret",host:"127.0.0.1:8888",telegramTestBase:s.URL}
 call:=func(key,body string)*httptest.ResponseRecorder{r:=httptest.NewRequest("POST","http://"+a.host+"/api/telegram-group-discover",strings.NewReader(body));r.Header.Set("X-Flow-Key",key);w:=httptest.NewRecorder();a.ServeHTTP(w,r);return w}
 if call("","{}").Code!=403||call("secret",`{"token":"`+token+`"}`).Code!=400||calls!=0{t.Fatal("gate")}
 w:=call("secret",`{"token":"`+token+`","confirm":true}`)
 if w.Code!=200||calls!=2||!strings.Contains(w.Body.String(),"Sales Flow")||strings.Contains(w.Body.String(),token){t.Fatal(w.Code,w.Body.String(),calls)}
}

func TestGroupDiscoveryPreservesWebhook(t *testing.T){
 const token="123456789:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdef"
 calls:=0
 s:=httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter,r *http.Request){
  calls++;if r.URL.Path!="/bot"+token+"/getWebhookInfo"{t.Error("must not poll or change webhook")}
  fmt.Fprint(w,`{"ok":true,"result":{"url":"https://example.invalid/secret-hook"}}`)
 }));defer s.Close()
 a:=&App{dir:t.TempDir(),key:"secret",host:"127.0.0.1:8888",telegramTestBase:s.URL}
 r:=httptest.NewRequest("POST","http://"+a.host+"/api/telegram-group-discover",strings.NewReader(`{"token":"`+token+`","confirm":true}`));r.Header.Set("X-Flow-Key","secret")
 w:=httptest.NewRecorder();a.ServeHTTP(w,r)
 if w.Code!=409||calls!=1||strings.Contains(w.Body.String(),"secret-hook"){t.Fatal(w.Code,calls,w.Body.String())}
}
