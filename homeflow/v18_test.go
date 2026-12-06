package main
import (
 "os"
 "os/exec"
 "path/filepath"
 "runtime"
 "strings"
 "testing"
 "time"
)
func TestV18DateRanges(t *testing.T){
 loc:=time.FixedZone("local",5*3600)
 now:=time.Date(2026,12,6,2,30,0,0,loc)
 for _,tc:=range []struct{period,date,start,end string}{
  {"today","","2026-12-06","2026-12-07"},{"yesterday","","2026-12-05","2026-12-06"},{"last7","","2026-11-30","2026-12-07"},{"date","2026-11-15","2026-11-15","2026-11-16"},
 }{
  a,b,e:=downloadDateRange(now,tc.period,tc.date)
  if e!=nil||a.Format("2006-01-02")!=tc.start||b.Format("2006-01-02")!=tc.end||a.Hour()!=0||b.Hour()!=0||a.Location()!=loc{t.Fatal(tc,a,b,e)}
 }
 for _,p:=range []string{"unknown","date"}{if _,_,e:=downloadDateRange(now,p,"2026-02-30");e==nil{t.Fatal(p)}}
}
func TestV18ExactPlan(t *testing.T){
 root:=t.TempDir();d:=&downloadsManager{root:root,organization:"Разобранное"}
 for _,n:=range []string{"Home Flow 15.zip","Home Flow 16.zip","report.pdf"}{
  p:=filepath.Join(root,n);if e:=os.WriteFile(p,[]byte(n),0600);e!=nil{t.Fatal(e)}
  old:=time.Now().Add(-time.Hour);if e:=os.Chtimes(p,old,old);e!=nil{t.Fatal(e)}
 }
 r:=d.previewPeriod(false,"","all","")
 if r["ok"]!=true||r["count"]!=3||r["moves"]!=nil||r["categories"]!=nil{t.Fatal(r)}
 id:=r["id"].(string);plan:=d.current(id);if plan["ok"]!=true||len(plan["moves"].([]downloadMove))!=3{t.Fatal(plan)}
 p:=filepath.Join(root,"late.pdf");_ = os.WriteFile(p,[]byte("late"),0600);old:=time.Now().Add(-time.Hour);_ = os.Chtimes(p,old,old)
 if len(d.current(id)["moves"].([]downloadMove))!=3{t.Fatal("plan rescanned")}
 if d.current("wrong")["ok"]!=false{t.Fatal("wrong id")}
 if r=d.apply(id);r["moved"]!=3{t.Fatal(r)}
 if _,e:=os.Stat(p);e!=nil{t.Fatal("unreviewed file moved")}
 if d.current(id)["ok"]!=false{t.Fatal("plan reused")}
}
func TestV18DateFilter(t *testing.T){
 if runtime.GOOS=="darwin"{t.Skip("creation time cannot be set with Chtimes")}
 root:=t.TempDir();d:=&downloadsManager{root:root,organization:"Разобранное"}
 now:=time.Now();today:=time.Date(now.Year(),now.Month(),now.Day(),0,0,0,0,now.Location())
 for i,n:=range []string{"a.pdf","b.pdf","c.pdf"}{
  p:=filepath.Join(root,n);_ = os.WriteFile(p,[]byte(n),0600);stamp:=today.AddDate(0,0,-1-i*7).Add(time.Hour);_ = os.Chtimes(p,stamp,stamp)
 }
 r:=d.previewPeriod(true,"","yesterday","")
 if r["ok"]!=true||r["count"]!=1||r["moves"].([]downloadMove)[0].Name!="a.pdf"{t.Fatal(r)}
 r=d.previewPeriod(true,"","last7","");if r["count"]!=1{t.Fatal(r)}
}
func TestV18ExistingProject(t *testing.T){
 root:=t.TempDir()
 _ = os.Mkdir(filepath.Join(root,"Client Orion"),0755)
 _ = os.WriteFile(filepath.Join(root,"Client Orion logo.psd"),[]byte("logo"),0600)
 _ = os.WriteFile(filepath.Join(root,"Client Orion website.pdf"),[]byte("site"),0600)
 _ = os.WriteFile(filepath.Join(root,"random.pdf"),[]byte("other"),0600)
 entries,e:=os.ReadDir(root);if e!=nil{t.Fatal(e)}
 r:=inferProjectNames(entries)
 if r["Client Orion logo.psd"]!="Client Orion"||r["Client Orion website.pdf"]!="Client Orion"||r["random.pdf"]!=""{t.Fatal(r)}
}
func TestV18TelegramSafety(t *testing.T){
 u,e:=telegramLink("@example_user");if e!=nil||u!="tg://resolve?domain=example_user"{t.Fatal(u,e)}
 u,e=telegramLink("https://t.me/example_user");if e!=nil||u!="tg://resolve?domain=example_user"{t.Fatal(u,e)}
 for _,x:=range []string{"Софа","@x","@example_user?text=hi","@example_user&send=true","https://t.me/+invite","https://t.me/example_user/123","https://t.me/example_user?start=1","https://t.me.evil.com/example_user"}{if _,e:=telegramLink(x);e==nil{t.Fatal("accepted",x)}}
 if validTelegramText("bad\x00",100)||validTelegramText("",100)||validTelegramText(strings.Repeat("x",101),100){t.Fatal("bad text")}
 if strings.Contains(telegramFocusedDraftScript,"keystroke")||strings.Contains(telegramFocusedDraftScript,"key code")||!strings.Contains(telegramFocusedDraftScript,"existing_draft")||!strings.Contains(telegramFocusedDraftScript,"AXFocusedUIElement"){t.Fatal("missing focused draft protections")}
 if strings.Contains(telegramDraftScript,"keystroke")||strings.Contains(telegramDraftScript,"key code")||!strings.Contains(telegramDraftScript,"existing_draft")||!strings.Contains(telegramDraftScript,"chat_changed"){t.Fatal("missing draft protection")}
}
func TestV18ScreenSafety(t *testing.T){
 app,pid,win,controls,e:=parseScreenSnapshot("ChatGPT\t123\tConversation\nAXButton\tRead aloud\nAXButton\tSend\nAXTextField\tprivate\nAXButton\tDuplicate\nAXButton\tDuplicate")
 if e!=nil||app!="ChatGPT"||pid!="123"||win!="Conversation"||len(controls)!=4{t.Fatal(app,pid,win,controls,e)}
 s:=&screenStore{snapshotID:"id",app:app,pid:pid,window:win,controls:controls,expires:time.Now().Add(time.Minute)}
 for _,v:=range []string{"2","3","4","5","-1","bad"}{if r:=s.prepare("id",v);r["ok"]!=false{t.Fatal(v,r)}}
 if r:=s.prepare("wrong","1");r["ok"]!=false{t.Fatal(r)}
 r:=s.prepare("id","1");if r["ok"]!=true{t.Fatal(r)}
 id:=r["id"].(string)
 if p:=s.proposalView(id);p["label"]!="Read aloud"||p["app"]!="ChatGPT"{t.Fatal(p)}
 s.app="System Settings";if r:=s.prepare("id","1");r["ok"]!=false{t.Fatal(r)}
 s.app=app;s.window="Home Flow";if r:=s.prepare("id","1");r["ok"]!=false{t.Fatal(r)}
 if !protectedControl("Отправить")||!protectedControl("Buy now")||protectedControl("Read aloud"){t.Fatal("control guard")}
 s.expires=time.Now().Add(-time.Second);if s.proposalView(id)["ok"]!=false{t.Fatal("expired proposal")}
}
func TestV18ImageConsentStore(t *testing.T){
 s:=&screenStore{imageID:"sample",image:[]byte{0xff,0xd8,0xff},imageUntil:time.Now().Add(time.Minute)}
 if s.imagePreview("wrong",false)["ok"]!=false{t.Fatal("wrong ID")}
 if r:=s.imagePreview("sample",false);r["data"]!="/9j/"||r["mime"]!="image/jpeg"{t.Fatal(r)}
 if r:=s.imagePreview("sample",true);r["ok"]!=true{t.Fatal(r)}
 if s.imagePreview("sample",true)["ok"]!=false||len(s.image)!=0{t.Fatal("image retained")}
}
func TestV18NativeScripts(t *testing.T){
 if runtime.GOOS!="darwin"{t.Skip("requires macOS")}
 for name,s:=range map[string]string{"search":telegramSearchScript,"draft":telegramDraftScript,"focused_draft":telegramFocusedDraftScript,"inspect":screenInspectScript,"press":screenPressScript}{
  t.Run(name,func(t *testing.T){b,e:=exec.Command("/usr/bin/osacompile","-o",filepath.Join(t.TempDir(),"test.scpt"),"-e",s).CombinedOutput();if e!=nil{t.Fatalf("%v: %s",e,b)}})
 }
}
