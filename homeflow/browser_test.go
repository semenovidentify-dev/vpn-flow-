package main

import (
 "context"
 "net/url"
 "os/exec"
 "path/filepath"
 "runtime"
 "strings"
 "testing"
)
func TestV13BrowserURL(t *testing.T){
 for _,s:=range []string{"https://example.com","https://www.youtube.com/watch?v=abcdefghijk","https://music.yandex.ru/"}{if _,e:=safeBrowserURL(s);e!=nil{t.Fatal(s,e)}}
 for _,s:=range []string{"file:///etc/passwd","javascript:alert(1)","http://example.com","https://127.0.0.1/","https://localhost/","https://x.local/","https://x.internal/","https://example.com:444/","https://example.com@evil.com/","https://example..com/","https://example.com\\evil","https://2130706433/","https://[::1]/","https://0x7f.0.0.0x1/"}{if _,e:=safeBrowserURL(s);e==nil{t.Fatal("accepted",s)}}
 q:="GVR & видео + 1"
 s,e:=browserSearchURL("youtube_search",q);if e!=nil{t.Fatal(e)}
 u,_:=url.Parse(s);if u.Query().Get("search_query")!=q||u.Host!="www.youtube.com"{t.Fatal(u)}
 if r:=browserCommand(context.Background(),map[string]string{"action":"shell"});r["ok"]!=false{t.Fatal(r)}
}
func TestV13YouTubeTarget(t *testing.T){
 for _,s:=range []string{"https://www.youtube.com/@GVR","https://www.youtube.com/channel/UCabc"}{if !validYouTubeTarget(s,true){t.Fatal(s)}}
 for _,s:=range []string{"https://www.youtube.com/watch?v=abcdefghijk","https://youtube.com/watch?v=abcdefghijk"}{if !validYouTubeTarget(s,false){t.Fatal(s)}}
 for _,s:=range []string{"https://youtube.com.evil.com/watch?v=abcdefghijk","https://www.youtube.com/redirect?q=evil","https://www.youtube.com/watch?v=abc","https://www.youtube.com/watch?v=abcdefghijk&x=1"}{if validYouTubeTarget(s,false){t.Fatal(s)}}
 q:="\");throw new Error('injected');//"
 s:=youtubeSelectionJS(q,false);if !strings.Contains(s,"const q=\"\\\"")||!strings.Contains(s,"new URLSearchParams"){t.Fatal("not encoded")}
}
func TestV13BrowserAppleScript(t *testing.T){
 if runtime.GOOS!="darwin"{t.Skip("AppleScript compiler requires macOS")}
 for name,s:=range map[string]string{"tabs":chromeTabScript,"youtube":youtubeJSScript}{
  t.Run(name,func(t *testing.T){b,e:=exec.Command("/usr/bin/osacompile","-o",filepath.Join(t.TempDir(),"test.scpt"),"-e",s).CombinedOutput();if e!=nil{t.Fatalf("%v: %s",e,b)}})
 }
}

func TestV13YouTubeJSBehavior(t *testing.T){
 if _,e:=exec.LookPath("node");e!=nil{t.Skip("Node is not installed")}
 runner:=`
 const vm=require('node:vm'),assert=require('node:assert/strict');
 const [search,video,play,pause,full,foreign]=process.argv.slice(1);
 const location={hostname:'www.youtube.com',protocol:'https:',pathname:'/results',origin:'https://www.youtube.com',href:'https://www.youtube.com/results?search_query=GVR',search:'?search_query=GVR'};
 const mk=(title,href)=>({querySelector:()=>({href,title,textContent:title,getAttribute:()=>title})});
 let rows=[mk('GVR','https://www.youtube.com/@gvr'),mk('Another','https://www.youtube.com/@other')];
 const document={querySelectorAll:()=>rows};
 const ctx={location,document,URL,URLSearchParams,Promise};
 const run=s=>JSON.parse(vm.runInNewContext(s,ctx));
 assert.equal(run(search).url,'https://www.youtube.com/@gvr');
 rows.push(mk('GVR','https://www.youtube.com/@gvr2'));assert.equal(run(search).status,'ambiguous');
 rows=[mk('Other','https://www.youtube.com/@other')];assert.equal(run(search).status,'no_exact_match');
 rows=[mk('GVR','https://evil.example/@gvr')];assert.equal(run(search).status,'no_exact_match');
 rows=[mk('GVR','https://www.youtube.com/watch?v=abcdefghijk')];assert.equal(run(video).url,'https://www.youtube.com/watch?v=abcdefghijk');
 location.pathname='/watch';location.search='?v=abcdefghijk';
 const v={paused:true,play(){this.paused=false;return Promise.resolve()},pause(){this.paused=true}};
 const player={querySelector:s=>s.includes('video')?v:{click(){document.fullscreenElement={}}},classList:{contains:()=>false}};
 document.querySelector=()=>player;
 assert.equal(run(foreign).status,'wrong_video');assert(v.paused);
 assert.equal(run(play).status,'confirmed');assert(!v.paused);
 assert.equal(run(pause).status,'confirmed');assert(v.paused);
 assert.equal(run(full).status,'confirmed');
 location.hostname='evil.example';assert.equal(run(play).status,'not_youtube');
 console.log('PASS: exact channel/video, ambiguity, origin, wrong-video guard, play/pause/fullscreen');
 `
 b,e:=exec.Command("node","-e",runner,youtubeSelectionJS("GVR",true),youtubeSelectionJS("GVR",false),youtubePlayerJS("video_play",true,"abcdefghijk"),youtubePlayerJS("video_pause",true,""),youtubePlayerJS("video_fullscreen",true,""),youtubePlayerJS("video_play",true,"zyxwvutsrqp")).CombinedOutput()
 if e!=nil{t.Fatalf("%v: %s",e,b)}
}
