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
func TestV14Downloads(t *testing.T){
 root:=t.TempDir()
 d:=&downloadsManager{root:root}
 old:=time.Now().Add(-time.Hour)
 put:=func(name,value string){
  t.Helper();p:=filepath.Join(root,name);if e:=os.WriteFile(p,[]byte(value),0600);e!=nil{t.Fatal(e)};if e:=os.Chtimes(p,old,old);e!=nil{t.Fatal(e)}
 }
 put("image.png","image");put("doc.pdf","doc");put("old.zip","archive");put("skip.app","app")
 if e:=os.WriteFile(filepath.Join(root,"new.png"),[]byte("new"),0600);e!=nil{t.Fatal(e)}
 if e:=os.Symlink(filepath.Join(root,"image.png"),filepath.Join(root,"link.png"));e!=nil{t.Fatal(e)}
 if e:=os.Mkdir(filepath.Join(root,"Изображения"),0755);e!=nil{t.Fatal(e)}
 if e:=os.WriteFile(filepath.Join(root,"Изображения","image.png"),[]byte("existing"),0600);e!=nil{t.Fatal(e)}
 p:=d.preview(false);if p["ok"]!=true||p["count"]!=2||p["moves"]!=nil||p["id"]!=nil{t.Fatal(p)}
 r:=d.preview(true);if r["ok"]!=true||len(r["moves"].([]downloadMove))!=2{t.Fatal(r)}
 id:=r["id"].(string)
 if d.apply("wrong")["ok"]!=false{t.Fatal("invalid id")}
 if e:=os.WriteFile(filepath.Join(root,"doc.pdf"),[]byte("changed"),0600);e!=nil{t.Fatal(e)}
 r=d.apply(id);if r["ok"]!=true||r["moved"]!=1||r["skipped"]!=1{t.Fatal(r)}
 if b,e:=os.ReadFile(filepath.Join(root,"Архивы","old.zip"));e!=nil||string(b)!="archive"{t.Fatal(e,string(b))}
 if _,e:=os.Stat(filepath.Join(root,"old.zip"));!os.IsNotExist(e){t.Fatal("original not moved")}
 if b,e:=os.ReadFile(filepath.Join(root,"Изображения","image.png"));e!=nil||string(b)!="existing"{t.Fatal("overwritten",e)}
 if b,e:=os.ReadFile(filepath.Join(root,"doc.pdf"));e!=nil||string(b)!="changed"{t.Fatal("modified file moved",e)}
 if d.apply(id)["ok"]!=false{t.Fatal("plan reused")}
}
func TestV14DownloadsCollisionAfterPreview(t *testing.T){
 root:=t.TempDir();d:=&downloadsManager{root:root};src:=filepath.Join(root,"a.pdf")
 if e:=os.WriteFile(src,[]byte("source"),0600);e!=nil{t.Fatal(e)}
 old:=time.Now().Add(-time.Hour);_ = os.Chtimes(src,old,old)
 r:=d.preview(true);id:=r["id"].(string)
 dir:=filepath.Join(root,"Документы");_ = os.Mkdir(dir,0755);dst:=filepath.Join(dir,"a.pdf");_ = os.WriteFile(dst,[]byte("target"),0600)
 r=d.apply(id);if r["moved"]!=0||r["skipped"]!=1{t.Fatal(r)}
 for p,want:=range map[string]string{src:"source",dst:"target"}{b,e:=os.ReadFile(p);if e!=nil||string(b)!=want{t.Fatal(p,e)}}
}
func TestV14PermissionsDiagnostic(t *testing.T){
 for raw,want:=range map[string]string{"something (-1743)":"Автоматизацию","something (-25211)":"Универсальный","something (-1728)":"не обязательно","something (-123)":"-123"}{
  if !strings.Contains(macDiagnostic(nil,raw).Error(),want){t.Fatal(raw)}
 }
 if !strings.Contains(macDiagnostic(context.DeadlineExceeded,"").Error(),"вовремя"){t.Fatal("timeout")}
}
func TestV14PageJS(t *testing.T){
 if _,e:=exec.LookPath("node");e!=nil{t.Skip("Node required")}
 runner:=`
 const vm=require('node:vm'),assert=require('node:assert/strict');
 const [search,list,pick,channel,scroll]=process.argv.slice(1);
 const location={hostname:'www.youtube.com',protocol:'https:',pathname:'/results',origin:'https://www.youtube.com',href:'https://www.youtube.com/results?search_query=GVR+Pixel',search:'?search_query=GVR+Pixel'};
 const mk=(title,href)=>({href,textContent:title,getAttribute:()=>title,querySelector:()=>({href,textContent:title,getAttribute:()=>title})});
 const rows=[mk('GVR: Pixel 10 обзор','https://www.youtube.com/watch?v=abcdefghijk'),mk('Другой ролик','https://www.youtube.com/watch?v=zyxwvutsrqp')];
 const document={querySelectorAll:()=>rows};
 const ctx={location,document,URL,URLSearchParams,Promise,innerHeight:500};
 const run=s=>JSON.parse(vm.runInNewContext(s,ctx));
 assert.equal(run(search).status,'matched');assert.equal(run(search).url,'https://www.youtube.com/watch?v=abcdefghijk');
 assert.equal(run(list).results.length,2);assert.equal(run(pick).url,'https://www.youtube.com/watch?v=zyxwvutsrqp');
 location.pathname='/@GVR';assert.equal(run(channel).url,'https://www.youtube.com/@GVR/videos');
 document.scrollingElement={scrollTop:0,scrollHeight:2000,scrollTo(o){this.scrollTop=o.top}};
 assert.equal(vm.runInNewContext(scroll,ctx),'confirmed');assert.equal(document.scrollingElement.scrollTop,400);
 location.hostname='localhost';assert.equal(vm.runInNewContext(scroll,ctx),'protected_tab');
 `
 b,e:=exec.Command("node","-e",runner,youtubeSelectionJS("GVR Pixel",false),youtubePageJS("youtube_results",0),youtubePageJS("youtube_pick",2),youtubePageJS("youtube_channel_videos",0),browserScrollJS("scroll_down")).CombinedOutput()
 if e!=nil{t.Fatalf("%v: %s",e,b)}
}
func TestV14NativeScripts(t *testing.T){
 if runtime.GOOS!="darwin"{t.Skip("requires macOS")}
 for name,s:=range map[string]string{"navigation":chromeNavigationScript,"scroll":chromeScrollScript,"shortcut":chromeYoutubeShortcutScript}{
  t.Run(name,func(t *testing.T){b,e:=exec.Command("/usr/bin/osacompile","-o",filepath.Join(t.TempDir(),"test.scpt"),"-e",s).CombinedOutput();if e!=nil{t.Fatalf("%v: %s",e,b)}})
 }
}

func TestV14YoutubeNativePreflight(t *testing.T){
 if _,e:=exec.LookPath("node");e!=nil{t.Skip("Node required")}
 runner:=`
 const vm=require('node:vm'),assert=require('node:assert/strict');
 const code=process.argv[1];
 const location={hostname:'www.youtube.com',protocol:'https:',pathname:'/watch',search:'?v=abcdefghijk'};
 const document={activeElement:null};
 const video={paused:true};
 const button={focus(){document.activeElement=this}};
 const player={querySelector:s=>s.includes('video')?video:button,classList:{contains:()=>false},contains:x=>x===button};
 document.querySelector=()=>player;
 const ctx={document,location,URLSearchParams};const run=()=>vm.runInNewContext(code,ctx);
 assert.equal(run(),'ready');
 video.paused=false;assert.equal(run(),'already');
 video.paused=true;document.activeElement={isContentEditable:true};assert.equal(run(),'focused_input');
 document.activeElement=null;location.search='?v=zyxwvutsrqp';assert.equal(run(),'changed');
 `
 b,e:=exec.Command("node","-e",runner,youtubeShortcutJS("video_play","abcdefghijk")).CombinedOutput()
 if e!=nil{t.Fatalf("%v: %s",e,b)}
}
func TestV14SpokenMusicNumber(t *testing.T){
 if musicWords("Гуф Маугли два")!=musicWords("Guf Маугли II"){t.Fatal("spoken number")}
}
