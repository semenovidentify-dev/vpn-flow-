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
func TestV16ProjectGrouping(t *testing.T){
 root:=t.TempDir()
 d:=&downloadsManager{root:root,organization:"Разобранное"}
 old:=time.Now().Add(-time.Hour)
 files:=[]string{"Home-Flow-15.zip","homeflow_v12.zip","Семёнов медиа 01.zip","SEMeNOV.MEDIA-2.psd","My Client v1.zip","My Client v2.zip","report.pdf","secret.pem","image.png"}
 for _,n:=range files{p:=filepath.Join(root,n);if e:=os.WriteFile(p,[]byte(n),0600);e!=nil{t.Fatal(e)};if e:=os.Chtimes(p,old,old);e!=nil{t.Fatal(e)}}
 r:=d.previewFor(false,"HomeFlow")
 if r["ok"]!=true||r["count"]!=2||r["moves"]!=nil{t.Fatal(r)}
 r=d.previewFor(true,"")
 if r["ok"]!=true||r["count"]!=8{t.Fatal(r)}
 plan:=r["moves"].([]downloadMove)
 byName:=map[string]string{}
 for _,m:=range plan{byName[m.Name]=m.Destination}
 for n,dest:=range map[string]string{"Home-Flow-15.zip":"Home Flow","homeflow_v12.zip":"Home Flow","Семёнов медиа 01.zip":"SEMENOV.MEDIA","SEMeNOV.MEDIA-2.psd":"SEMENOV.MEDIA","My Client v1.zip":"My Client","My Client v2.zip":"My Client","report.pdf":filepath.Join("Разобранное","Документы")}{
  if byName[n]!=dest{t.Fatalf("%s: %q != %q",n,byName[n],dest)}
 }
 id:=r["id"].(string);r=d.apply(id);if r["moved"]!=8{t.Fatal(r)}
 for n,dest:=range byName{b,e:=os.ReadFile(filepath.Join(root,dest,n));if e!=nil||string(b)!=n{t.Fatal(n,e)}}
 if _,e:=os.Stat(filepath.Join(root,"secret.pem"));e!=nil{t.Fatal("secret moved")}
 if _,e:=requestedProject("../x");e==nil{t.Fatal("path traversal")}
 if !oldHomeFlowName("Home Flow 15.app")||oldHomeFlowName("Home Flow 20.app")||oldHomeFlowName("Home Flow.app"){t.Fatal("version guard")}
}
func TestV16ProjectCollision(t *testing.T){
 root:=t.TempDir();d:=&downloadsManager{root:root,organization:"Разобранное"}
 src:=filepath.Join(root,"Home-Flow-15.zip");_ = os.WriteFile(src,[]byte("old"),0600);old:=time.Now().Add(-time.Hour);_ = os.Chtimes(src,old,old)
 outside:=t.TempDir();if e:=os.Symlink(outside,filepath.Join(root,"Home Flow"));e!=nil{t.Fatal(e)}
 if r:=d.previewFor(true,"Home Flow");r["count"]!=0{t.Fatal(r)}
}
func TestV16HabitAndKeyStore(t *testing.T){
 root:=t.TempDir();s:=&habitsStore{path:filepath.Join(root,"habits.json")}
 now:=time.Date(2026,12,6,20,0,0,0,time.Local)
 args:=map[string]string{"action":"site","value":"youtube","query":"private"}
 s.record("browser",args,ok(object{}),now)
 s.record("browser",args,ok(object{}),now)
 s.record("browser",map[string]string{"action":"search","query":"private"},ok(object{}),now)
 s.record("browser",map[string]string{"action":"site","value":"music"},object{"ok":false},now)
 v:=s.summary()["habits"].(map[string]habitCount);if len(v)!=1||v["site:youtube"].Evening!=2{t.Fatal(v)}
 b,e:=os.ReadFile(s.path);if e!=nil||strings.Contains(string(b),"private"){t.Fatal("private text stored",e)}
 if f,e:=os.Stat(s.path);e!=nil||f.Mode().Perm()!=0600{t.Fatal("permissions")}
 s.command("disable");s.record("browser",args,ok(object{}),now)
 if s.summary()["enabled"]!=false{t.Fatal("disable")}
 s.command("enable");if s.summary()["habits"].(map[string]habitCount)["site:youtube"].Count!=2{t.Fatal("recorded while disabled")}
 s.command("clear");if s.summary()["enabled"]!=false{t.Fatal("clear")}
 key:=strings.Repeat("x",40);bundle:=filepath.Join(root,"bundle.key");_ = os.WriteFile(bundle,[]byte(key),0600)
 path:=filepath.Join(root,"gemini.key")
 if k:=loadGeminiKey(path,bundle,"");k!=key{t.Fatal("migration")}
 if k:=readGeminiKey(path);k!=key{t.Fatal("durable key")}
 if f,e:=os.Stat(path);e!=nil||f.Mode().Perm()!=0600{t.Fatal("key perms")}
 if validGeminiKey("key with whitespace")||validGeminiKey(strings.Repeat("x",513)){t.Fatal("bad key")}
}
func TestV16BrowserScope(t *testing.T){
 a,b,c,e:=browserScope("https://www.youtube.com/watch?v=abcdefghijk")
 if e!=nil||a!="youtube"||b!="https://www.youtube.com/"||c!="https://youtube.com/"{t.Fatal(a,b,c,e)}
 a,_,_,e=browserScope("https://music.yandex.ru/");if e!=nil||a!="music.yandex.ru"{t.Fatal(a,e)}
 if _,_,_,e=browserScope("http://127.0.0.1:123/");e==nil{t.Fatal("voice tab target allowed")}
 if !strings.Contains(managedChromeScript,"my siteMatches(URL of t")||!strings.Contains(managedChromeScript,"previousID"){t.Fatal("tab ownership guard")}
}
func TestV16FullscreenPreflight(t *testing.T){
 if _,e:=exec.LookPath("node");e!=nil{t.Skip("Node required")}
 runner:=`
 const vm=require('node:vm'),assert=require('node:assert/strict');
 const [enter,exit]=process.argv.slice(1);
 const location={hostname:'www.youtube.com',protocol:'https:',pathname:'/watch',search:'?v=abcdefghijk'};
 const document={activeElement:null,hasFocus:()=>true};
 const button={focus(){document.activeElement=this}};
 const video={};
 const player={querySelector:s=>s.includes('video')?video:button,classList:{contains:()=>false}};
 document.querySelector=()=>player;
 const ctx={location,document,URLSearchParams};
 const run=s=>vm.runInNewContext(s,ctx);
 assert.equal(run(enter),'ready');assert.equal(document.activeElement,button);
 document.fullscreenElement=player;assert.equal(run(enter),'already');assert.equal(run(exit),'ready');
 document.fullscreenElement=null;document.activeElement={isContentEditable:true};assert.equal(run(enter),'focused_input');
 document.activeElement=null;document.hasFocus=()=>false;assert.equal(run(enter),'focus_failed');
 location.search='?v=zyxwvutsrqp';assert.equal(run(enter),'changed');
 `
 b,e:=exec.Command("node","-e",runner,fullscreenPreflightJS("video_fullscreen","abcdefghijk"),fullscreenPreflightJS("video_exit_fullscreen","abcdefghijk")).CombinedOutput()
 if e!=nil{t.Fatalf("%v: %s",e,b)}
}
func TestV16VisibleProgress(t *testing.T){
 if _,e:=exec.LookPath("node");e!=nil{t.Skip("Node required")}
 runner:=`
 const vm=require('node:vm'),assert=require('node:assert/strict');
 const location={hostname:'www.youtube.com',protocol:'https:',pathname:'/@GVR/videos',origin:'https://www.youtube.com',href:'https://www.youtube.com/@GVR/videos'};
 const card={querySelector:s=>s.includes('progress')?{style:{width:'42%'}}:null};
 const mk=(title,id,has)=>({href:'https://www.youtube.com/watch?v='+id,textContent:title,getAttribute:k=>k==='title'?title:null,closest:()=>has?card:null,querySelector:()=>null});
 const links=[mk('Видео 1','abcdefghijk',true),mk('Видео 2','zyxwvutsrqp',false)];
 const document={querySelectorAll:s=>s.startsWith('a#video-title')?links:[]};
 const r=JSON.parse(vm.runInNewContext(process.argv[1],{document,location,URL,URLSearchParams}));
 assert.equal(r.results[0].progress,42);assert.equal(r.results[1].progress,null);
 `
 b,e:=exec.Command("node","-e",runner,youtubePageJS("youtube_results",0)).CombinedOutput()
 if e!=nil{t.Fatalf("%v: %s",e,b)}
}
func TestV16AppleScripts(t *testing.T){
 if runtime.GOOS!="darwin"{t.Skip("requires macOS")}
 for name,s:=range map[string]string{"managed-tabs":managedChromeScript,"fullscreen":fullscreenKeyboardScript}{
  t.Run(name,func(t *testing.T){b,e:=exec.Command("/usr/bin/osacompile","-o",filepath.Join(t.TempDir(),"test.scpt"),"-e",s).CombinedOutput();if e!=nil{t.Fatalf("%v: %s",e,b)}})
 }
}
