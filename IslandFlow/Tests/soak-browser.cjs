const {chromium}=require(process.env.RUNNER_TEMP+"/island-playwright/node_modules/playwright");
const fs=require("fs"),cp=require("child_process"),path=require("path"),assert=require("assert");
const {E,APP,PID,probe,RUNNER_TEMP}=process.env;const ext=path.join(APP,"Contents/Resources/ChromeExtension");
const socket="/tmp/islandflow-chrome-"+process.getuid()+"/media.sock";
const delay=ms=>new Promise(r=>setTimeout(r,ms));
function run(...args){return cp.execFileSync(probe,args,{encoding:"utf8"}).trim()}
const pointSize=run("permissions").match(/screen_points=\(([^)]+)\)/);
assert(pointSize,"could not measure desktop");
const dimensions=pointSize[1].split(",").map(Number);
assert.equal(dimensions.length,4);const center=dimensions[0]+dimensions[2]/2;
assert(Number.isFinite(center));
console.log("Screen",run("permissions"),"centre",center);
function rect(){return run("window",PID).split("\n").map(v=>v.split(" ").map(Number)).find(r=>r.length===4&&Math.abs(r[0]+r[2]/2-center)<8&&r[1]>=20&&r[2]>=120&&r[2]<=400&&r[3]>=25&&r[3]<=325)||null}
function clicks(x,y){run("click",String(x),String(y))}
async function waitFor(fn,timeout=20000){const t=Date.now();while(Date.now()-t<timeout){if(await fn())return;await delay(200)}throw Error("Timed out expected UI")}
function stats(){
 const ids=cp.execFileSync("pgrep",["-x","IslandFlow"],{encoding:"utf8"}).trim().split(/\s+/);
 const data=cp.execFileSync("ps",["-p",ids.join(","),"-o","pid=,time=,rss="],{encoding:"utf8"});
 return data.trim().split("\n").map(line=>{const [pid,time,rss]=line.trim().split(/\s+/);return {pid,role:pid===PID?"app":"nativeHost",cpu:time.split(":").reduce((a,b)=>a*60+Number(b),0),rssMiB:Number(rss)/1024}})
}
function sockets(){
 const ids=stats().map(r=>r.pid);
 for(const id of ids){try{let out=cp.execFileSync("lsof",["-Pan","-p",id,"-i"],{encoding:"utf8",stdio:["ignore","pipe","ignore"]});assert(!out.trim(),`unexpected TCP/UDP socket in ${id}: ${out}`)}catch(e){if(e.status!==1)throw e}}
}
function wav(){const samples=16000,b=Buffer.alloc(44+samples*2);b.write("RIFF",0);b.writeUInt32LE(b.length-8,4);b.write("WAVEfmt ",8);b.writeUInt32LE(16,16);b.writeUInt16LE(1,20);b.writeUInt16LE(1,22);b.writeUInt32LE(8000,24);b.writeUInt32LE(16000,28);b.writeUInt16LE(2,32);b.writeUInt16LE(16,34);b.write("data",36);b.writeUInt32LE(samples*2,40);return b.toString("base64")}
function html(title){return '<!doctype html><meta charset="utf-8"><button id="go">Play synthetic audio</button><audio id="a" loop src="data:audio/wav;base64,'+wav()+'"></audio><script>navigator.mediaSession.metadata=new MediaMetadata({title:'+JSON.stringify(title)+',artist:"Synthetic fixture"});go.onclick=async()=>{await a.play();navigator.mediaSession.playbackState="playing"};a.onpause=()=>navigator.mediaSession.playbackState="paused";</script>'}
(async()=>{
 const context=await chromium.launchPersistentContext(path.join(RUNNER_TEMP,"iflow-chrome-profile"),{channel:"chromium",headless:false,ignoreDefaultArgs:["--disable-extensions"],args:["--disable-extensions-except="+ext,"--load-extension="+ext,"--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost"]});
 let phase="startup",samples=[],previous=null,alive=true,err=null;
 const start=Date.now();
 async function sample(){
  const data=stats(),now=Date.now(),hostCount=data.filter(x=>x.role==="nativeHost").length;assert(data.some(x=>x.role==="app"),"app exited");
  let rates=data.map(r=>{const old=previous?.data.find(x=>x.pid===r.pid);return {...r,cpuPercent:old?(r.cpu-old.cpu)*100/((now-previous.now)/1000):null}});
  const row={seconds:(now-start)/1000,phase,hostCount,socket:fs.existsSync(socket),panel:rect()!=null,rates};
  fs.appendFileSync(path.join(E,"soak.jsonl"),JSON.stringify(row)+"\n");samples.push(row);previous={now,data};
  assert(hostCount<=1,"multiple concurrent native hosts");
  if(phase==="hidden"){assert(hostCount===0&&!row.socket&&!row.panel,"hidden still active")}
  if(samples.length%6===1)sockets();
 }
 const monitor=(async()=>{while(alive){try{await sample()}catch(e){err=e;alive=false;break}await delay(10000)}})();
 async function hold(ms){let end=Date.now()+ms;while(Date.now()<end){if(err)throw err;await delay(Math.min(1000,end-Date.now()))}}
 async function ready(){for(const w of context.serviceWorkers()){if(await w.evaluate(()=>!!port&&ready))return true}return false}
 async function newPage(title){const page=await context.newPage();await page.goto("https://music.yandex.ru/"+encodeURIComponent(title));await page.click("#go");return page}
 async function compact(){return !!rect()&&rect()[3]<80}
 async function collapse(){let r=rect();if(r&&r[3]===216){clicks(r[0]+328,r[1]+40)}await waitFor(compact)}
 async function hideRestore(){
  cp.execFileSync("open",["-a","Finder"]);await delay(600);
  phase="hiding";try{run("context",PID,"Скрыть и приостановить опрос")}catch{await delay(350);let m=run("all",PID).split("\n").map(v=>v.split(" ").map(Number)).find(r=>r.length===4&&r[1]<25&&r[2]>120&&r[3]>100);assert(m);clicks(m[0]+m[2]/2,m[1]+36)}
  await waitFor(()=>!rect()&&!fs.existsSync(socket)&&stats().every(x=>x.pid===PID));run("move","15","400");phase="hidden";await hold(35000);
  phase="restore";const t=Date.now();run("status",PID);await waitFor(ready,45000);await delay(1000);await collapse();console.log("PASS soak hide/reveal seconds",(Date.now()-t)/1000);phase="playing";
 }
 try{
  await context.route("https://music.yandex.ru/**",r=>r.fulfill({status:200,contentType:"text/html",body:html(decodeURIComponent(new URL(r.request().url()).pathname.slice(1)))}));
  let p=await newPage("Synthetic soak 1");await waitFor(ready);await delay(600);console.log("Installed panel",run("window",PID));await waitFor(compact);phase="playing";
  console.log("PASS soak started actual browser and app");
  await hold(180000); // 3m stable playback
  phase="changing";let q=await newPage("Synthetic soak 2");await p.close();p=q;await waitFor(ready);await waitFor(compact);phase="playing";console.log("PASS soak tab switch 1");
  await hold(120000);await hideRestore(); // 5m + 35s hidden
  await hold(120000); // ~7m
  let r=rect();clicks(r[0]+r[2]/2,r[1]+r[3]/2);await waitFor(()=>rect()&&rect()[3]>200);await delay(400);r=rect();clicks(r[0]+180,r[1]+122);await waitFor(()=>p.locator("#a").evaluate(m=>m.paused));await delay(800);clicks(r[0]+180,r[1]+122);await waitFor(()=>p.locator("#a").evaluate(m=>!m.paused));await collapse();console.log("PASS soak pause/resume");
  await hold(120000); // ~9m
  phase="changing";q=await newPage("Synthetic soak 3");await p.close();p=q;await waitFor(ready);await waitFor(compact);phase="playing";console.log("PASS soak tab switch 2");
  await hold(60000);await hideRestore(); // ~10m + hidden
  await hold(180000); // ~13m stable
  phase="closing";await p.close();await waitFor(()=>!rect()&&stats().every(x=>x.pid===PID));phase="idle";await hold(30000);console.log("PASS soak idle after tab close");
  p=await newPage("Synthetic soak 4");await waitFor(ready);await waitFor(compact);phase="playing";console.log("PASS soak reopen tab");
  const remaining=1200000-(Date.now()-start);if(remaining>0)await hold(remaining);
  phase="closing";await p.close();await waitFor(()=>!rect()&&stats().every(x=>x.pid===PID));phase="idle";await hold(15000);
  if(err)throw err;await sample();
  const app=samples.flatMap(x=>x.rates.filter(r=>r.role==="app"));const host=samples.flatMap(x=>x.rates.filter(r=>r.role==="nativeHost"));
  const med=a=>{a=[...a].sort((a,b)=>a-b);return a[Math.floor(a.length/2)]};
  const summary={durationSeconds:(Date.now()-start)/1000,samples:samples.length,hostMax:Math.max(...samples.map(x=>x.hostCount)),appRSS:{first:app[0].rssMiB,last:app.at(-1).rssMiB,median:med(app.map(x=>x.rssMiB)),max:Math.max(...app.map(x=>x.rssMiB))},playingSamples:samples.filter(x=>x.phase==="playing").length,missingPlaying:samples.filter(x=>x.phase==="playing"&&(!x.panel||x.hostCount!==1||!x.socket)).length,appCPUmed:med(app.filter(x=>x.cpuPercent!==null).map(x=>x.cpuPercent)),hostRSSmed:med(host.map(x=>x.rssMiB)),hostCPUmed:med(host.filter(x=>x.cpuPercent!==null).map(x=>x.cpuPercent))};
  fs.writeFileSync(path.join(E,"soak-summary.json"),JSON.stringify(summary,null,2));assert(summary.durationSeconds>=1200 && summary.samples>=100,"short soak");
  assert(summary.playingSamples>=80 && !summary.missingPlaying,"incomplete active sample");
  assert(samples.some(s=>s.phase==="hidden")&&samples.some(s=>s.phase==="idle"),"missing phase");
  console.log("PASS actual 20-minute soak",JSON.stringify(summary));
 }finally{alive=false;await context.close();await monitor}
})().catch(err=>{console.error(err);process.exit(1)});
