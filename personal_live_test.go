package main

import (
 "encoding/json"
 "net/http/httptest"
 "os"
 "strconv"
 "strings"
 "testing"
 "time"
)

// Opt-in real MTProto integration: only Telegram TEST DCs and a dedicated,
// pre-registered test account. No production user, bot, or channel data.
// Credentials are read from the process environment, never printed.
func TestLivePersonalAuthorizationAndRestore(t *testing.T) {
 phone:=os.Getenv("SALES_FLOW_TEST_DC_PHONE")
 idText:=os.Getenv("SALES_FLOW_TEST_API_ID")
 hash:=os.Getenv("SALES_FLOW_TEST_API_HASH")
 if phone=="" || idText=="" || hash=="" {t.Skip("dedicated Telegram test account not configured")}
 id,err:=strconv.Atoi(idText)
 if err!=nil||id<=0||!telegramAppHash.MatchString(hash){t.Fatal("invalid test application credentials")}
 if len(phone)!=11||!strings.HasPrefix(phone,"+99966")||!telegramPhone.MatchString(phone){t.Fatal("only reserved test phone numbers are permitted")}
 dc,err:=strconv.Atoi(phone[6:7])
 if err!=nil||dc<1||dc>3{t.Fatal("invalid test DC")}
 dir:=t.TempDir()
 vault:=&fakeConnectionVault{values:map[string][]byte{}}
 newApp:=func()*App{return &App{dir:dir,personalTestDC:dc,connectionTestVault:vault}}
 call:=func(a *App,q personalRequest)int{
  b,e:=json.Marshal(q);if e!=nil{t.Fatal("encode request")}
  r:=httptest.NewRequest("POST","/api/personal",strings.NewReader(string(b)))
  w:=httptest.NewRecorder()
  a.handlePersonal(w,r)
  return w.Code
 }
 stop:=func(a *App){
  done:=a.stopPersonal(false)
  if done!=nil{select{case <-done:case <-time.After(20*time.Second):t.Fatal("session worker failed to stop")}}
 }
 waitConnected:=func(a *App,allowPrompts bool){
  deadline:=time.Now().Add(90*time.Second)
  for time.Now().Before(deadline){
   switch a.personalSnapshot().Phase{
   case "connected": if !a.personalReady(){t.Fatal("invalid connected state")};return
   case "error": t.Fatal("Telegram rejected test authorization or transport failed")
   case "code":
    if !allowPrompts{t.Fatal("restore unexpectedly requested code")}
    if call(a,personalRequest{Action:"answer",Value:strings.Repeat(strconv.Itoa(dc),5)})!=200{t.Fatal("test code rejected locally")}
   case "password":
    if !allowPrompts{t.Fatal("restore unexpectedly requested password")}
    pass:=os.Getenv("SALES_FLOW_TEST_DC_PASSWORD")
    if pass==""{t.Fatal("test account requires its 2FA password")}
    if call(a,personalRequest{Action:"answer",Value:pass})!=200{t.Fatal("test password rejected locally")}
   }
   time.Sleep(100*time.Millisecond)
  }
  t.Fatal("Telegram integration timed out")
 }
 a:=newApp();defer stop(a)
 if call(a,personalRequest{Action:"connect",Phone:phone,personalConfig:personalConfig{APIID:id,APIHash:hash}})!=200{t.Fatal("connect rejected")}
 waitConnected(a,true)
 stop(a)
 if len(vault.values[a.personalKey()+"-session"])==0{t.Fatal("session was not saved")}
 b:=newApp();defer stop(b)
 if call(b,personalRequest{Action:"restore"})!=200{t.Fatal("restore rejected")}
 waitConnected(b,false)
 stop(b)
 if call(b,personalRequest{Action:"forget"})!=200{t.Fatal("forget rejected")}
}
