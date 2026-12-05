package main

import("testing";"net/http";"net/http/httptest";"strings";"fmt";"encoding/json")
func TestTelegramGroupCheckMatrix(t *testing.T){
 const token="123456789:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdef"
 const chat="-1001234567890"
 for _,v:=range []struct{status,kind string;permissions,member,send,want,fail bool}{
 {"administrator","supergroup",false,false,false,true,false},
 {"member","group",true,false,false,true,false},
 {"member","group",false,false,false,false,false},
 {"restricted","supergroup",false,true,true,true,false},
 {"restricted","supergroup",true,true,false,false,false},
 {"left","group",true,false,false,false,false},
 {"kicked","group",true,false,false,false,false},
 {"administrator","channel",true,false,false,false,true},
 }{t.Run(v.status+v.kind+fmt.Sprint(v.permissions,v.send),func(t *testing.T){
  calls:=0
  s:=httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter,r *http.Request){
   calls++
   if r.Method!="POST"{t.Error("unexpected method")}
   var q map[string]any;if e:=json.NewDecoder(r.Body).Decode(&q);e!=nil{t.Error(e)}
   switch strings.TrimPrefix(r.URL.Path,"/bot"+token+"/"){
   case "getMe":fmt.Fprint(w,`{"ok":true,"result":{"id":123456789,"is_bot":true}}`)
   case "getChat":if q["chat_id"]!=chat{t.Error("chat")};fmt.Fprintf(w,`{"ok":true,"result":{"id":-1001234567890,"title":"Test group","type":%q,"permissions":{"can_send_messages":%t}}}`,v.kind,v.permissions)
   case "getChatMember":if q["chat_id"]!=chat||q["user_id"]!=float64(123456789){t.Error("member query")};fmt.Fprintf(w,`{"ok":true,"result":{"status":%q,"user":{"id":123456789},"is_member":%t,"can_send_messages":%t}}`,v.status,v.member,v.send)
   default:t.Error("unexpected network side effect");w.WriteHeader(404)
   }
  }));defer s.Close()
  got,e:=checkTelegramGroup(s.URL,token,chat)
  if (e!=nil)!=v.fail||got.CanSend!=v.want{t.Fatal(got,e)}
  if (!v.fail&&calls!=3)||(v.fail&&calls!=2){t.Fatal(calls)}
 })}
}
func TestGroupCheckGate(t *testing.T){
 a:=&App{dir:t.TempDir(),key:"secret",host:"127.0.0.1:8888",telegramTestBase:"http://127.0.0.1:1"}
 call:=func(key,body string)int{r:=httptest.NewRequest("POST","http://"+a.host+"/api/telegram-group-check",strings.NewReader(body));r.Header.Set("X-Flow-Key",key);w:=httptest.NewRecorder();a.ServeHTTP(w,r);return w.Code}
 if call("","{}")!=403||call("secret","{}")!=400{t.Fatal("gate")}
 a.notifyMu.Lock();defer a.notifyMu.Unlock()
 if call("secret",`{"token":"123456789:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdef","chat":"-1001234567890"}`)!=409{t.Fatal("concurrency gate")}
}
