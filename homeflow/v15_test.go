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
func TestV15YouTubeTitles(t *testing.T){
 if _,e:=exec.LookPath("node");e!=nil{t.Skip("Node required")}
 runner:=`
 const vm=require('node:vm'),assert=require('node:assert/strict');
 const [list,pick,current]=process.argv.slice(1);
 const location={hostname:'www.youtube.com',protocol:'https:',pathname:'/@GVR/videos',origin:'https://www.youtube.com',href:'https://www.youtube.com/@GVR/videos',search:''};
 const link=(title,text,aria,id)=>({href:'https://www.youtube.com/watch?v='+id,textContent:text,getAttribute:k=>k==='title'?title:k==='aria-label'?aria:'',querySelector:()=>null});
 const thumb=link('', '12:34','12:34','abcdefghijk');
 const proper=link('Реальный заголовок','Реальный заголовок','Реальный заголовок — 12 минут','abcdefghijk');
 const second=link('Второй ролик','Второй ролик','','zyxwvutsrqp');
 const bad=link('', '11:22','11:22','abcdefghij0');
 const heading={textContent:'Ролик из новой карточки',getAttribute:()=>null,matches:()=>false,closest:()=>null};
 const third=link('', '22:10','22:10','abcdefghij1');
 const card={querySelector:s=>s.includes('h3')?heading:third};
 const document={title:'GVR - YouTube',querySelector:()=>null,querySelectorAll:s=>s.startsWith('a#video-title')?[thumb,proper,second,bad]:[card]};
 const ctx={location,document,URL,URLSearchParams,Promise};
 const run=s=>JSON.parse(vm.runInNewContext(s,ctx));
 const r=run(list);
 assert.equal(r.status,'listed');assert.equal(r.page,location.href);
 assert.deepEqual(r.results.map(v=>v.title),['Реальный заголовок','Второй ролик','Ролик из новой карточки']);
 assert.equal(run(pick).url,'https://www.youtube.com/watch?v=zyxwvutsrqp');
 assert.equal(run(current).title,'GVR');
 location.hostname='evil.example';assert.equal(run(list).status,'not_youtube');
 `
 b,e:=exec.Command("node","-e",runner,youtubePageJS("youtube_results",0),youtubePageJS("youtube_pick",2),youtubePageJS("youtube_current",0)).CombinedOutput()
 if e!=nil{t.Fatalf("%v: %s",e,b)}
}
func TestV15YouTubeSnapshot(t *testing.T){
 var s youtubeSnapshot
 page:="https://www.youtube.com/@GVR/videos"
 items:=[]ytCandidate{{Title:"One",URL:"https://www.youtube.com/watch?v=abcdefghijk"},{Title:"Two",URL:"https://www.youtube.com/watch?v=zyxwvutsrqp"},{Title:"invalid",URL:"https://evil.example/watch?v=abcdefghijk"}}
 s.save(page,items)
 if r,ok:=s.lookup(page,2);!ok||r.Title!="Two"{t.Fatal(r,ok)}
 if _,ok:=s.lookup(page,3);ok{t.Fatal("invalid item")}
 if _,ok:=s.lookup("https://www.youtube.com/@other/videos",1);ok{t.Fatal("different page")}
 s.until=time.Now().Add(-time.Second)
 if _,ok:=s.lookup(page,1);ok{t.Fatal("stale")}
 if !sameYouTubePage("https://www.youtube.com/@GVR/featured","https://www.youtube.com/@GVR")||sameYouTubePage("https://www.youtube.com/@other/videos",page){t.Fatal("page identity")}
}
func TestV15DownloadsOrganization(t *testing.T){
 root:=t.TempDir();d:=&downloadsManager{root:root,organization:"Разобранное"}
 src:=filepath.Join(root,"report.pdf")
 if e:=os.WriteFile(src,[]byte("report"),0600);e!=nil{t.Fatal(e)}
 old:=time.Now().Add(-time.Hour);if e:=os.Chtimes(src,old,old);e!=nil{t.Fatal(e)}
 r:=d.preview(true);if r["ok"]!=true||r["organization"]!="Разобранное"{t.Fatal(r)}
 id:=r["id"].(string);r=d.apply(id);if r["moved"]!=1{t.Fatal(r)}
 p:=filepath.Join(root,"Разобранное","Документы","report.pdf")
 if b,e:=os.ReadFile(p);e!=nil||string(b)!="report"{t.Fatal(e)}
 if _,e:=os.Stat(src);!os.IsNotExist(e){t.Fatal("not moved")}
 if _,e:=os.Stat(filepath.Join(root,"Документы"));!os.IsNotExist(e){t.Fatal("unexpected folder")}
}
func TestV15DownloadsOrganizationSymlink(t *testing.T){
 root:=t.TempDir();d:=&downloadsManager{root:root,organization:"Разобранное"}
 if e:=os.Symlink(t.TempDir(),filepath.Join(root,"Разобранное"));e!=nil{t.Fatal(e)}
 if _,e:=d.destination("Документы");e==nil{t.Fatal("symlink accepted")}
}
func TestV15NativeScripts(t *testing.T){
 if runtime.GOOS!="darwin"{t.Skip("requires macOS")}
 for name,s:=range map[string]string{"navigate":chromeNavigateYouTubeScript,"context":desktopContextScript}{
  t.Run(name,func(t *testing.T){b,e:=exec.Command("/usr/bin/osacompile","-o",filepath.Join(t.TempDir(),"test.scpt"),"-e",s).CombinedOutput();if e!=nil{t.Fatalf("%v: %s",e,b)}})
 }
}
func TestV15ProtectedNavigation(t *testing.T){
 if isYouTubePage("https://www.youtube.com.evil.example/watch?v=abcdefghijk")||isYouTubePage("https://user@www.youtube.com/watch?v=abcdefghijk"){t.Fatal("invalid origin")}
 if !strings.Contains(chromeNavigateYouTubeScript,"URL of t is not expectedPage"){t.Fatal("missing guard")}
}
