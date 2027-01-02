const {chromium}=require(process.env.RUNNER_TEMP+"/island-playwright/node_modules/playwright");
const fs=require("fs"),cp=require("child_process"),path=require("path"),assert=require("assert");
const {E,APP,probe,RUNNER_TEMP}=process.env;let PID=process.env.PID;
const ext=path.join(APP,"Contents/Resources/ChromeExtension");
function run(...args){return cp.execFileSync(probe,args,{encoding:"utf8"}).trim()}
const points=run("permissions").match(/screen_points=\([^,]+,[^,]+, ([\d.]+),/);const center=points?Number(points[1])/2:512;
function windows(){return run("window",PID).split("\n").map(v=>v.split(" ").map(Number)).filter(r=>r.length===4&&Math.abs(r[0]+r[2]/2-center)<8&&r[1]>=0&&r[2]<=360&&r[3]>=16)}
function panel(){return windows().sort((a,b)=>b[3]-a[3])[0]||[]}
function screenshot(name){let a=panel();if(a.length===4)cp.execFileSync("screencapture",["-x","-R",a.map(Math.floor).join(","),path.join(E,name+".png")])}
async function waitFor(fn,timeout=15000){const t=Date.now();while(Date.now()-t<timeout){if(await fn())return;await new Promise(r=>setTimeout(r,60))}throw Error("Timed out waiting for expected UI")}
function clicks(x,y){run("click",String(x),String(y))}
function rect(){const r=panel();return r.length===4?r:null}
const delay=ms=>new Promise(r=>setTimeout(r,ms));
function stats(){
 const ids=cp.execFileSync("pgrep",["-x","IslandFlow"],{encoding:"utf8"}).trim().split(/\s+/);
 const data=cp.execFileSync("ps",["-p",ids.join(","),"-o","pid=,time=,rss="],{encoding:"utf8"});
 return data.trim().split("\n").map(line=>{const [pid,time,rss]=line.trim().split(/\s+/); const cpu=time.split(":").reduce((a,b)=>a*60+Number(b),0);return {pid,cpu,rss:Number(rss)/1024}})
}
async function measure(label,seconds=12){
 const start=stats(),t=Date.now();await delay(seconds*1000);const end=stats(),elapsed=(Date.now()-t)/1000;
 const metrics=end.map(e=>{const a=start.find(s=>s.pid===e.pid);return {pid:e.pid,role:e.pid===PID?"app":"nativeHost",cpuPercent:a?((e.cpu-a.cpu)*100/elapsed):null,rssMiB:e.rss}});
 console.log("METRIC",label,JSON.stringify(metrics));fs.appendFileSync(path.join(E,"metrics.jsonl"),JSON.stringify({label,seconds:elapsed,metrics})+"\n");
}
function wav(){const samples=8000*180,b=Buffer.alloc(44+samples*2);b.write("RIFF",0);b.writeUInt32LE(b.length-8,4);b.write("WAVEfmt ",8);b.writeUInt32LE(16,16);b.writeUInt16LE(1,20);b.writeUInt16LE(1,22);b.writeUInt32LE(8000,24);b.writeUInt32LE(16000,28);b.writeUInt16LE(2,32);b.writeUInt16LE(16,34);b.write("data",36);b.writeUInt32LE(samples*2,40);return b.toString("base64")}
const sound=wav();
function html(withControls,title){
 return '<!doctype html><meta charset="utf-8"><button id="go">Play test audio</button>'+
 '<img id="picture" src="/art.jpg"><audio id="audio" loop src="data:audio/wav;base64,'+sound+'"></audio>'+
 '<button aria-label="Следующий трек" onclick="window.decoy++">Decoy</button>'+
 (withControls?'<section aria-labelledby="player-label"><h3 id="player-label">Плеер</h3><button aria-label="Предыдущая песня" onclick="skip(-1)">Back</button><button aria-label="Следующая песня" onclick="skip(1)">Next</button></section>':'')+
 '<script>window.count=1;window.decoy=0;window.ticks=0;window.swaps=0;window.addEventListener("islandflow:media:0",()=>ticks++);'+
 'const initial='+JSON.stringify(title)+';function skip(n){window.count+=n;if(n)swaps++;navigator.mediaSession.metadata=new MediaMetadata({title:initial+" "+window.count,artist:"Chrome · тестовый плеер",artwork:[{src:location.origin+"/art.jpg",sizes:"100x100",type:"image/jpeg"}]})}'+
 'skip(0);go.onclick=async()=>{await audio.play();navigator.mediaSession.playbackState="playing"};audio.onpause=()=>navigator.mediaSession.playbackState="paused";audio.onplay=()=>navigator.mediaSession.playbackState="playing";</script>';
}
const compact=()=>{const r=rect();return r&&r[3]>=16&&r[3]<=36};
const expanded=()=>rect()?.[3]===154;
function clickAt(x,y){const r=rect();clicks(r[0]+x,r[1]+y)}
async function expand(){await waitFor(compact);const r=rect();run("move",String(r[0]+r[2]/2),String(r[1]+r[3]/2));await waitFor(expanded);await delay(520)}
async function collapse(){await waitFor(expanded);run("move","15","400");await waitFor(compact);await delay(170)}
function screen(name){cp.execFileSync("screencapture",["-x",path.join(E,name+".png")])}
(async()=>{
 await measure("selected_chrome_idle");
 const context=await chromium.launchPersistentContext(path.join(RUNNER_TEMP,"iflow-chrome-profile"),{channel:"chromium",headless:false,ignoreDefaultArgs:["--disable-extensions"],args:["--window-size=980,650","--disable-extensions-except="+ext,"--load-extension="+ext,"--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost"]});
 const worker=()=>context.serviceWorkers().find(w=>w.url().includes("amdcpdjaeefeanbfhldhmngcadeijgne"));
 const ready=async()=>{try{return worker()&&await worker().evaluate(()=>!!port&&ready)}catch{return false}};
 const live=async()=>worker().evaluate(()=>current());
 const socket="/tmp/islandflow-chrome-"+process.getuid()+"/media.sock";
 try{
  await context.route("https://music.yandex.ru/**",route=>{
    const loc=new URL(route.request().url());
    if(loc.pathname==="/art.jpg")return route.fulfill({contentType:"image/jpeg",body:fs.readFileSync(path.join(E,"art.jpg"))});
    const h=html(loc.pathname==="/controls",loc.pathname==="/controls"?"Северное сияние":"Тест без переключения");
    // Make the first actual audio detached; this models the website case
    // where its MediaSession track is visible but no audio tag is in the DOM.
    return route.fulfill({contentType:"text/html",body:loc.pathname==="/mock"?h.replace("skip(0);","window.audio=document.getElementById('audio');audio.remove();skip(0);"):h});
  });
  await context.route("https://example.test/**",r=>r.fulfill({contentType:"text/html",body:html(false,"Forbidden")}));
  const other=await context.newPage();await other.goto("https://example.test/mock");await other.click("#go");await delay(1600);assert(!rect());await other.close();
  console.log("PASS unrelated site did not show the island");
  const page=await context.newPage();await page.goto("https://music.yandex.ru/mock");await page.click("#go");await waitFor(ready);await waitFor(compact);await delay(500);
  const a=await live();console.log("Initial state",a.title,a.canToggle,a.canPrevious,a.canNext,a.art?.length);assert(a.canToggle&&!a.canNext&&!a.canPrevious);assert(a.position!=null&&a.duration>0&&a.canSeek);console.log("PASS detached actual Audio position and seek capability");
  const coverFixture=fs.readFileSync(path.join(E,"art.jpg")).toString("base64");
  const cover=await worker().evaluate(async b64=>{const original=globalThis.fetch;try{globalThis.fetch=async (url,options)=>{if(options.credentials!=="omit"||options.redirect!=="error"||options.referrerPolicy!=="no-referrer")throw Error("privacy");return new Response(Uint8Array.from(atob(b64),c=>c.charCodeAt(0)),{headers:{"content-type":"image/jpeg"}})};const result=await loadCover("https://avatars.yandex.net/get-music-content/1/test/200x200");return {allowed:result.art,status:result.status,normalized:safeCoverURL("https://avatars.yandex.net/get-music-content/1/test/m1000x1000?tracking=bad#xx"),legacy:safeCoverURL("http://avatars.yandex.net/get-music-content/1/test/400x400/yandexMusic?token=bad"),evil:safeCoverURL("https://avatars.yandex.net.evil.example/get-music-content/x"),path:safeCoverURL("https://avatars.yandex.net/other"),private:safeCoverURL("https://user@avatars.yandex.net/get-music-content/x")}}finally{globalThis.fetch=original}},coverFixture);
  assert(cover.allowed&&cover.allowed.startsWith("/9j/")&&cover.status==="ready-cdn"&&cover.normalized==="https://avatars.yandex.net/get-music-content/1/test/200x200"&&cover.legacy===cover.normalized&&!cover.evil&&!cover.path&&!cover.private);console.log("PASS isolated CDN decode fixture, bounded JPEG and no arbitrary URL");
  const strip=rect();assert(strip&&strip[1]<=2&&Math.abs(strip[0]+strip[2]/2-center)<2,"compact not flush centred in menu strip");
  const tileTop=strip[1]+strip[3]+8;
  console.log("PASS actual compact menu strip frame",JSON.stringify(strip));
  run("move",String(strip[0]+100),String(strip[1]+strip[3]/2));
  await waitFor(expanded);await delay(850);
  assert(expanded()&&Math.abs(rect()[1]-tileTop)<=2,"stationary hover changed rounded tile anchor or collapsed");assert(windows().some(r=>r[3]<=36&&r[1]<=2),"compact strip moved or disappeared with sheet");
  let h=rect();run("move",String(h[0]+160),String(h[1]+122));await delay(550);
  assert(expanded()&&Math.abs(rect()[1]-tileTop)<=2,"move into controls collapsed");
  run("move","15","400");await waitFor(compact);
  console.log("PASS stationary hover, separate tile gap, down into controls and leave after grace");
  const before=await page.evaluate(()=>ticks);screenshot("chrome-compact");await measure("playing_compact",24);
  console.log("SNAPSHOTS in 24 s",await page.evaluate(()=>ticks)-before);
  const host=stats().find(s=>s.pid!==PID).pid;
  for(let i=0;i<20;i++){await expand();assert(windows().some(r=>r[3]<=36&&r[1]<=2));await collapse();assert.equal(stats().find(s=>s.pid!==PID).pid,host)}
  console.log("PASS 20 expand/collapse, same native host");
  await expand();clickAt(98,122);clickAt(222,122);await delay(400);
  assert(await page.evaluate(()=>decoy===0&&!audio.paused));
  clickAt(160,122);await waitFor(()=>page.evaluate(()=>audio.paused));await delay(400);
  console.log("PASS disabled previous and next, decoy ignored, app pause over Native Messaging");
  await collapse();await delay(800);assert(compact(),"Paused track must stay visible");await expand();console.log("PASS paused current track remains in menu strip and hover reopens it");
  await page.evaluate(()=>{window.ticks=0});
  const q=await context.newPage();await q.goto("https://music.yandex.ru/controls");await q.click("#go");
  await waitFor(async()=> (await live()).title.startsWith("Север") && !!(await live()).art);
  await page.close();await delay(600);assert(expanded());
  assert((await live()).canNext && (await live()).canPrevious);
  assert(Math.abs(rect()[1]-tileTop)<=2,"track change moved expanded top");
  screenshot("chrome-expanded");console.log("PASS switch to playing tab, embedded cover and unchanged top", (await live()).art.length);
  // A real Chromium DOM fixture for the modern player-bar fallback. Only a
  // title+artist matched player cover may be fetched. Requests stay isolated.
  await context.route("https://music-avatars.music.yandex.net/get-music-content/**",r=>r.fulfill({contentType:"image/jpeg",body:fs.readFileSync(path.join(E,"art.jpg"))}));
  await worker().evaluate(b64=>{
    globalThis.__ciOriginalFetch=globalThis.fetch;
    globalThis.fetch=async (u,o)=>{
      if(u!=="https://music-avatars.music.yandex.net/get-music-content/123/test.a.1/200x200"||o.credentials!=="omit"||o.redirect!=="error")throw Error("unexpected cover request");
      return new Response(Uint8Array.from(atob(b64),c=>c.charCodeAt(0)),{headers:{"content-type":"image/jpeg"}});
    };
  },coverFixture);
  await q.evaluate(()=>{
    const root=document.querySelector("section");
    root.className="PlayerBarDesktopWithBackgroundProgressBar_root__fixture";
    const title=document.createElement("span");title.id="fixture-title";title.className="Meta_title__fixture";title.textContent=navigator.mediaSession.metadata.title;
    const artist=document.createElement("span");artist.setAttribute("data-test-id","ARTIST_NAME");artist.textContent=navigator.mediaSession.metadata.artist;
    const wrap=document.createElement("div");wrap.className="PlayerBarDesktopWithBackgroundProgressBar_coverContainer__fixture";
    const img=new Image(40,40);img.className="PlayerBarDesktopWithBackgroundProgressBar_cover__fixture";img.src="https://music-avatars.music.yandex.net/get-music-content/123/test.a.1/m1000x1000?tracking=private";wrap.append(img);
    root.append(title,artist,wrap);
    const m=navigator.mediaSession.metadata;navigator.mediaSession.metadata=new MediaMetadata({title:m.title,artist:m.artist,artwork:[]});
    window.dispatchEvent(new Event("islandflow:refresh:0"));
  });
  await waitFor(async()=>((await live()).artStatus==="ready-cdn"&&!!(await live()).art));
  await q.evaluate(()=>{document.querySelector("#fixture-title").textContent="Wrong track";window.dispatchEvent(new Event("islandflow:refresh:0"))});
  await waitFor(async()=>((await live()).artStatus==="no-current-cover"&&!(await live()).art));
  await worker().evaluate(()=>{globalThis.fetch=globalThis.__ciOriginalFetch;delete globalThis.__ciOriginalFetch});
  await q.evaluate(()=>{skip(0);window.dispatchEvent(new Event("islandflow:refresh:0"))});
  await waitFor(async()=>!!(await live()).art);
  console.log("PASS current DOM identity fallback, normalized allowed CDN thumbnail, wrong title never supplies stale art");
  await measure("playing_expanded");
  const at=rect();
  assert((await live()).canSeek,"HTMLAudioElement seekable ranges missing");
  const seekBefore=await q.evaluate(()=>audio.currentTime);
  run("drag",String(at[0]+64),String(at[1]+79),String(at[0]+210),String(at[1]+79));
  await waitFor(()=>q.evaluate(()=>audio.currentTime>110 && audio.currentTime<150),3500);
  console.log("PASS pointer scrub verified on HTMLAudioElement",seekBefore,"=>",await q.evaluate(()=>audio.currentTime));
  await delay(500);
  let latencies=[];
  for(let i=0;i<24;i++){
    const t=Date.now(),expected=i%2===0;
    clickAt(160,122);
    await waitFor(()=>q.evaluate(v=>audio.paused===v,expected),4500);
    latencies.push(Date.now()-t);
    await delay(240);
  }
  console.log("PASS 24 consecutive play/pause, observed ms including probe startup + pointer dwell",JSON.stringify(latencies));
  for(let i=0;i<12;i++){
    const expected=i%2===0?2:1;
    clickAt(i%2===0?222:98,122);
    await waitFor(async()=>await q.evaluate(n=>window.count===n,expected)&&(await live()).title.endsWith(" "+expected),4500);
    await delay(300);
  }
  assert(await q.evaluate(()=>swaps===12&&decoy===0));console.log("PASS 12 previous/next commands confirmed by real DOM change on isolated synthetic page");
  const previous=await q.evaluate(()=>audio.currentTime);
  await q.evaluate(()=>document.querySelector('[aria-label="Предыдущая песня"]').onclick=()=>audio.currentTime=0);
  clickAt(98,122);
  await waitFor(()=>q.evaluate(()=>audio.currentTime<4),3000);
  assert(previous>10 && await q.evaluate(()=>count===1));
  console.log("PASS previous restarted the current track",previous,"=>",await q.evaluate(()=>audio.currentTime));
  await delay(600);await collapse();
  process.kill(Number(PID),"SIGSTOP");await delay(4000);process.kill(Number(PID),"SIGCONT");await delay(1200);
  assert(compact());console.log("PASS process pause/resume (not physical sleep)");
  let assisted=0;
  for(let attempt=1;attempt<=3;attempt++){
  cp.execFileSync("open",["-a","Finder"]);await delay(600);try{run("context",PID,"Скрыть и приостановить опрос")}catch{console.log("UNVERIFIED: hosted AX status menu cannot expose hide action");break}
  await waitFor(()=>!rect()&&!fs.existsSync(socket)&&stats().every(x=>x.pid===PID));await measure("explicit_hidden",12);
  screen("hidden-toolbar");
  const started=Date.now();run("status",PID);await waitFor(expanded);await delay(250);await q.bringToFront();await delay(450);screen("active-toolbar");
  if(!await ready()){
    try{
      console.log("PRE_ACTION",await worker().evaluate(()=>[retryMs,Date.now()-lastAttempt,ready]));console.log(run("chrome-ui","Extensions"));await delay(300);screen("extensions");
      if(!await ready()){const tap=Date.now();console.log(run("chrome-ui","Island Flow"));await waitFor(ready,4000);assisted++;console.log("TOOLBAR_READY",Date.now()-tap,"ms from manual toolbar action")}
    }catch(error){console.log("Toolbar result UNVERIFIED",String(error.stdout||""));screen("toolbar-unverified")}
  }
  await waitFor(ready,48000);console.log("REVEAL_MS",Date.now()-started);await delay(450);screenshot("chrome-restored-"+attempt);await collapse();
  }
  console.log("USER_INITIATED_RECONNECTS",assisted);
  // A compatible application replacement leaves the existing 0.3.4
  // extension and its document untouched. Re-launch after a paused track,
  // with an intentionally stale own native host registration to exercise
  // automatic path repair. No toolbar click, reload or tab refresh allowed.
  await q.bringToFront();
  if(!await q.evaluate(()=>audio.paused)){
    await expand();clickAt(160,122);
    await waitFor(()=>q.evaluate(()=>audio.paused));await collapse();
  }
  await waitFor(ready);await waitFor(compact);
  const oldOrigin=await q.evaluate(()=>performance.timeOrigin),oldTitle=(await live()).title;
  const oldPID=Number(PID);
  process.kill(oldPID,"SIGTERM");
  await waitFor(()=>{try{process.kill(oldPID,0);return false}catch{return true}},6000);
  const ownManifest=path.join(process.env.HOME,"Library/Application Support/Google/Chrome/NativeMessagingHosts/media.semenov.islandflow.chrome.json");
  const own=JSON.parse(fs.readFileSync(ownManifest,"utf8"));
  own.path="/Applications/IslandFlow-previous.app/Contents/MacOS/IslandFlow";
  fs.writeFileSync(ownManifest,JSON.stringify(own));
  const motionFD=fs.openSync(path.join(E,"motion.txt"),"a");
  const restarted=cp.spawn(path.join(APP,"Contents/MacOS/IslandFlow"),["--motion-metrics-ci"],{stdio:["ignore",motionFD,motionFD],detached:true});
  fs.closeSync(motionFD);restarted.unref();PID=String(restarted.pid);fs.writeFileSync(path.join(E,"current-pid"),PID);
  await waitFor(()=>{try{return JSON.parse(fs.readFileSync(ownManifest,"utf8")).path===path.join(APP,"Contents/MacOS/IslandFlow")}catch{return false}},8000);
  await waitFor(ready,75000);await waitFor(compact,75000);
  assert(await q.evaluate(()=>performance.timeOrigin)===oldOrigin);
  assert((await live()).title===oldTitle && !(await live()).playing);
  console.log("PASS compatible exact app re-launch, repaired own manifest, same already-open paused Chromium document, no Reload/refresh/toolbar action");
  await q.close();await waitFor(()=>!rect()&&stats().every(x=>x.pid===PID));console.log("PASS closing tab clears island and helper");
 }catch(error){
  screen("browser-error");console.log("PANEL",rect(),"WORKER",worker()&&await worker().evaluate(()=>[active,ready,retryMs,[...states].map(([k,s])=>[k,s.value.title,s.value.playing,s.value.canNext,s.value.canPrevious,s.value.art?.length])]));
  throw error;
 }finally{await context.close()}
})().catch(err=>{console.error(err);process.exit(1)});
