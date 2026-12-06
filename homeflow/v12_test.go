package main
import (
 "context"
 "os"
 "os/exec"
 "path/filepath"
 "runtime"
 "strings"
 "testing"
 "time"
)
func TestV12DisplayAliases(t *testing.T){
 for _,name:=range []string{"display_on","display_off"}{
  sc:=scenarioStep{Tool:name}
  if !validStep(sc)||canonicalStep(sc).Tool!="display"{t.Fatal(sc)}
  if validStep(scenarioStep{Tool:name,Args:map[string]string{"action":"invalid"}}){t.Fatal("extra args accepted")}
 }
 s:=&scenarioStore{path:filepath.Join(t.TempDir(),"scenarios.json")}
 var got []scenarioStep
 run:=func(_ context.Context,st scenarioStep)object{got=append(got,st);return ok(object{})}
 args:=map[string]string{"action":"create","name":"Экран","steps":`[{"tool":"display_off"},{"tool":"display_on","args":{}},{"tool":"close_app","args":{"app":"telegram"}},{"tool":"music","args":{"action":"play_track","value":"Guf Маугли II"}}]`}
 if r:=s.command(context.Background(),args,run);r["ok"]!=true||len(got)!=0{t.Fatal(r)}
 if r:=s.command(context.Background(),map[string]string{"action":"run","name":"Экран"},run);r["ok"]!=true||len(got)!=4||got[0].Args["action"]!="off"||got[1].Args["action"]!="on"{t.Fatal(r,got)}
 if validStep(scenarioStep{Tool:"close_app",Args:map[string]string{"app":"chrome"}}){t.Fatal("voice transport closure accepted")}
}
func TestV12Alarm(t *testing.T){
 p:=filepath.Join(t.TempDir(),"alarms.json");s:=newAlarmStore(p)
 now:=time.Date(2026,12,6,9,0,0,0,time.FixedZone("local",4*3600))
 if r:=s.command(map[string]string{"action":"timer","minutes":"0"},now);r["ok"]!=false{t.Fatal(r)}
 r:=s.command(map[string]string{"action":"timer","minutes":"5","label":"Чай"},now);if r["ok"]!=true{t.Fatal(r)}
 v:=r["alarm"].(alarm);if !v.At.Equal(now.Add(5*time.Minute)){t.Fatal(v)}
 if f,e:=os.Stat(p);e!=nil||f.Mode().Perm()!=0600{t.Fatal("permissions")}
 s=newAlarmStore(p)
 if a,_,e:=s.claimDue(now);e!=nil||a!=nil{t.Fatal(a,e)}
 if a,_,e:=s.claimDue(now.Add(5*time.Minute));e!=nil||a==nil||a.ID!=v.ID{t.Fatal(a,e)}
 if a,_,e:=s.claimDue(now.Add(5*time.Minute));e!=nil||a!=nil{t.Fatal("duplicate",a,e)}
 s.finish(v.ID,"fired");list:=s.command(map[string]string{"action":"list"},now)["alarms"].([]alarm);if list[0].Status!="fired"{t.Fatal(list)}
 r=s.command(map[string]string{"action":"set","at":"08:00"},now);if r["ok"]!=true||r["alarm"].(alarm).At.Day()!=7{t.Fatal(r)}
 id:=r["alarm"].(alarm).ID
 if r=s.command(map[string]string{"action":"cancel","id":id},now);r["ok"]!=true{t.Fatal(r)}
 r=s.command(map[string]string{"action":"timer","minutes":"1"},now);if r["ok"]!=true{t.Fatal(r)}
 if a,_,e:=s.claimDue(now.Add(10*time.Minute));e!=nil||a!=nil{t.Fatal(a,e)}
 list=s.command(map[string]string{"action":"list"},now)["alarms"].([]alarm);if list[len(list)-1].Status!="missed"{t.Fatal(list)}
}
func TestV12NoteAndAppValidation(t *testing.T){
 if h:=noteHTML("<x>","&\nHello");strings.Contains(h,"<x>")||!strings.Contains(h,"&lt;x&gt;")||!strings.Contains(h,"&amp;<br>Hello"){t.Fatal(h)}
 if closeMac(context.Background(),"chrome")["ok"]!=false||windowMac(context.Background(),"chrome","close_window")["ok"]!=false{t.Fatal("protected app")}
 if createAppleNote(context.Background(),"","")["ok"]!=false{t.Fatal("empty note accepted")}
}
func TestV12CompileAppleScripts(t *testing.T){
 if runtime.GOOS!="darwin"{t.Skip("AppleScript compiler requires macOS")}
 for name,script:=range map[string]string{"close":closeAppScript,"window":windowAppScript,"notes":notesCreateScript,"chatgpt":chatReadScript}{
  t.Run(name,func(t *testing.T){b,e:=exec.Command("/usr/bin/osacompile","-o",filepath.Join(t.TempDir(),"test.scpt"),"-e",script).CombinedOutput();if e!=nil{t.Fatalf("%v: %s",e,b)}})
 }
}
