// Actual APK + actual packaged Mac web UI. The test HTTP service has no user data.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),util=require('node:util');
const execFile=util.promisify(require('node:child_process').execFile);
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const {createServer,KEY}=require('./real_ui_server.cjs');
const pkg=process.env.MF_PACKAGE||'media.musicflow.remote.candidate',activity=pkg+'/media.musicflow.remote.MainActivity';
const output=path.resolve(process.env.MF_TEST_OUTPUT||'musicflow-screenshots');fs.mkdirSync(output,{recursive:true});
const adbPath=process.env.ADB||'adb',adbPrefix=JSON.parse(process.env.ADB_ARGS||'[]');
const adb=async(...args)=>(await execFile(adbPath,[...adbPrefix,...args.map(String)],{encoding:'utf8',timeout:45000,maxBuffer:8*1024*1024})).stdout;
const quote=v=>"'"+String(v).replace(/'/g,"'\\''")+"'";
const shell=(...args)=>adb('shell',args.map(quote).join(' '));
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
async function wait(check,message,timeout=30000){const end=Date.now()+timeout;while(Date.now()<end){if(await check())return;await sleep(150);}throw Error(message);}
async function ui(){await shell('uiautomator','dump','/sdcard/mf-real-ui.xml');const xml=await shell('cat','/sdcard/mf-real-ui.xml');return [...xml.matchAll(/<node\b([^>]*)>/g)].map(m=>Object.fromEntries([...m[1].matchAll(/([\w-]+)="([^"]*)"/g)].map(a=>[a[1],a[2]])));}
async function node(predicate){let found;await wait(async()=>{try{found=(await ui()).find(predicate);return !!found;}catch{return false;}},'Native UI element not found');return found;}
async function tapNode(n){const [x1,y1,x2,y2]=n.bounds.match(/\d+/g).map(Number);await shell('input','tap',(x1+x2)/2,(y1+y2)/2);}
async function shot(name){const {stdout}=await execFile(adbPath,[...adbPrefix,'exec-out','screencap','-p'],{encoding:'buffer',timeout:20000,maxBuffer:12*1024*1024});fs.writeFileSync(path.join(output,name+'.png'),stdout);}
(async()=>{
 const fixture=createServer(),s=fixture.state;await new Promise(ok=>fixture.server.listen(Number(process.env.PORT||18766),'127.0.0.1',ok));const port=fixture.server.address().port;
 let browser,page,forward;const checks=[];const pass=text=>{checks.push(text);console.log('PASS '+text);};
 try{
  if(process.env.MF_APK)await adb('install','-r',path.resolve(process.env.MF_APK));
  const sdk=Number((await shell('getprop','ro.build.version.sdk')).trim());
  await shell('am','force-stop',pkg);await shell('pm','clear',pkg);
  if(sdk>=37)await shell('pm','grant',pkg,'android.permission.ACCESS_LOCAL_NETWORK');
  await shell('input','keyevent','KEYCODE_WAKEUP');await shell('wm','dismiss-keyguard');await shell('cmd','statusbar','collapse');await shell('logcat','-c');
  await shell('am','start','-W','-n',activity);
  await tapNode(await node(n=>n.class==='android.widget.EditText'));
  await shell('input','text','http://10.0.2.2:'+port+'/#'+KEY);
  if((await shell('dumpsys','input_method')).includes('mInputShown=true'))await shell('input','keyevent','4');
  await tapNode(await node(n=>n.text==='Подключить'));
  await wait(()=>s.requests.some(r=>r.path==='/api/status'&&!r.native&&r.authorized),'Web UI did not authorize');
  if(process.env.MF_BASELINE==='1'){
   await node(n=>n.text===fixture.tracks[8].title);await sleep(1500);await shot('android-player');
   const before=s.commands.length;const art=await node(n=>(n['content-desc']||n.text||'').includes('Обложка'));
   const [x1,y1,x2,y2]=art.bounds.match(/\d+/g).map(Number);
   await shell('input','touchscreen','swipe',x1+(x2-x1)*.8,(y1+y2)/2,x1+(x2-x1)*.2,(y1+y2)/2,220);
   await wait(()=>s.commands.length===before+1,'Baseline swipe command');await node(n=>n.text===fixture.tracks[9].title);await sleep(800);await shot('android-after-swipe');
   assert.equal(s.commands.at(-1).action,'next');pass('Packaged baseline APK: actual player and one manual next swipe');
   fs.writeFileSync(path.join(output,'android-results.json'),JSON.stringify({sdk,package:pkg,checks,requests:s.requests,commands:s.commands},null,2));return;
  }
  await node(n=>n.text===fixture.tracks[8].title);
  const pid=(await shell('pidof',pkg)).trim();
  await wait(async()=>(await shell('cat','/proc/net/unix')).includes('webview_devtools_remote_'+pid),'WebView debugger not ready');
  forward=(await adb('forward','tcp:0','localabstract:webview_devtools_remote_'+pid)).trim();
  // Save a diagnostic even if the embedded WebView inspector cannot attach.
  await shot('00-android-player-before-inspector');
  // WebView does not implement Browser.setDownloadBehavior. Playwright >=1.60
  // can attach without applying desktop context defaults (workflow pins 1.65.2).
  browser=await chromium.connectOverCDP('http://127.0.0.1:'+forward,{noDefaults:true});page=browser.contexts()[0].pages()[0];assert(page);
  const errors=[];page.on('pageerror',e=>errors.push(String(e)));
  await page.waitForFunction(()=>window.__mfArtworkV3&&document.getElementById('cover').naturalWidth===400&&!document.getElementById('mf-native-ambient').hidden);
  assert.equal(await page.locator('#player-screen svg').count()>5,true);pass('API '+sdk+': full packaged Mac UI, artwork and raster ambient loaded in APK');
  const geometry=await page.evaluate(()=>{const r=e=>{const b=e.getBoundingClientRect();return {x:b.x,y:b.y,width:b.width,height:b.height,bottom:b.bottom};};const p=document.querySelector('.buttons .primary');return {viewport:[innerWidth,innerHeight],primary:r(p),repeat:r(document.getElementById('repeat')),lyrics:r(document.getElementById('lyrics')),border:getComputedStyle(p).borderTopWidth,filter:getComputedStyle(p).backdropFilter,arrows:getComputedStyle(document.querySelector('[data-action=next] svg')).color};});
  assert(geometry.repeat.y>=geometry.primary.bottom&&geometry.lyrics.y>=geometry.primary.bottom);assert.equal(geometry.border,'0px');assert.equal(geometry.filter,'none');pass('Two real rows, centered controls, no primary border/backdrop filter');
  // An 80ms stationary touch produces a normal WebView click. Android's zero-
  // duration `input tap` can emit pointerdown/up without a synthesized click.
  // DOM rectangles are viewport-relative; adb input uses physical screen coordinates.
  async function screenRect(selector){
   const p=await page.locator(selector).evaluate(e=>{const r=e.getBoundingClientRect();return {x:r.x,y:r.y,w:r.width,h:r.height,vw:innerWidth,vh:innerHeight,ratio:devicePixelRatio,disabled:!!e.disabled};});
   const web=await node(n=>n.class==='android.webkit.WebView'&&n.bounds);
   const [x1,y1,x2,y2]=web.bounds.match(/\d+/g).map(Number);
   assert(x2>x1&&y2>y1&&p.vw>0&&p.vh>0,'Invalid WebView geometry');
   const sx=(x2-x1)/p.vw,sy=(y2-y1)/p.vh;
   assert(Math.abs(sx-p.ratio)<.15&&Math.abs(sy-p.ratio)<.15,'WebView scale mismatch: '+JSON.stringify({p,bounds:web.bounds,sx,sy}));
   const point=(fx,fy)=>[Math.round(x1+(p.x+p.w*fx)*sx),Math.round(y1+(p.y+p.h*fy)*sy)];
   console.log('Touch geometry '+JSON.stringify({selector,p,bounds:web.bounds,center:point(.5,.5)}));
   return {point,disabled:p.disabled};
  }
  async function tap(selector){const p=await screenRect(selector);assert(!p.disabled,selector+' is disabled');const xy=p.point(.5,.5);await shell('input','touchscreen','swipe',...xy,...xy,80);}
  // Capture real input routing before the first swipe, not only after it succeeds.
  await page.evaluate(()=>{
   window.__mfTouchTrace=[];
   for(const type of ['pointerdown','pointermove','pointerup','pointercancel','touchstart','touchmove','touchend','touchcancel','gotpointercapture','lostpointercapture']){
    document.addEventListener(type,e=>{
     const p=e.changedTouches?.[0]||e;
     const target=e.target;
     const row={type,x:p.clientX,y:p.clientY,pointerType:e.pointerType||'touch',target:target.id||target.tagName,cover:!!target.closest?.('#swipe-cover'),cancelable:e.cancelable};
     window.__mfTouchTrace.push(row);
     if(window.__mfTouchTrace.length>256)window.__mfTouchTrace.shift();
    },{capture:true,passive:true});
   }
  });
  async function swipe(direction){const before=s.commands.length;const p=await screenRect('#swipe-cover');await shell('input','touchscreen','swipe',...p.point(direction===1?.8:.2,.5),...p.point(direction===1?.2:.8,.5),220);await wait(()=>s.commands.length>before,'Swipe did not send a command');await page.waitForFunction(()=>!pending&&!coverHandoff&&displayedArtKey===currentTrack.cover);}
  await shot('01-android-player');await page.waitForFunction(()=>prefetched.has(library[9].cover));
  let before=s.commands.length;await swipe(1);assert.equal(s.commands.length,before+1);assert.equal(s.commands.at(-1).action,'next');
  before=s.commands.length;await swipe(-1);assert.equal(s.commands.length,before+1);assert.equal(s.commands.at(-1).action,'previous');pass('Manual touch swipes send exactly one next/previous, never seek(0)');
  before=s.commands.length;await page.evaluate(()=>{window.__events=[];for(const t of ['pointerdown','pointerup','touchstart','touchend','click'])document.addEventListener(t,e=>window.__events.push({t,x:e.clientX,y:e.clientY,target:e.target.outerHTML.slice(0,120)}),true);});await tap('[data-action=previous]');await page.waitForFunction(()=>!pending&&currentTrack.id==='107');assert.equal(s.commands.length,before+1);assert.equal(s.commands.at(-1).action,'previous');pass('One previous button tap selects previous track');
  s.progress=47;s.playing=true;await page.evaluate(()=>tick(true));await tap('[data-action=toggle]');await page.waitForFunction(()=>!pending&&!timeline.playing);s.progress=0;await page.evaluate(()=>tick(true));assert(await page.evaluate(()=>timeline.position>=47));pass('Pause retains position through repeated zero status');
  await page.evaluate(()=>{const e=document.getElementById('seek');e.value='85';e.dispatchEvent(new Event('input',{bubbles:true}));e.dispatchEvent(new Event('change',{bubbles:true}));});await page.waitForFunction(()=>!pending&&timeline.position===85);assert.equal(s.commands.at(-1).action,'seek');pass('Real seek control moves timeline');
  await tap('#lyrics');await page.waitForFunction(()=>view==='lyrics'&&!nav);assert.equal(await page.locator('.lyric-line.active').textContent(),'Мы идём навстречу новому рассвету');await shot('02-android-lyrics');pass('Lyrics active line follows pause/seek state');
  await tap('#lyrics-close');await page.waitForFunction(()=>view==='player'&&!nav);await tap('#tab-library');await page.waitForFunction(()=>view==='queue'&&!nav);await page.waitForFunction(()=>document.querySelectorAll('.row-art img').length>=6);await shot('03-android-queue');pass('Actual queue renders individual visible artwork');
  await page.locator('#track-list').evaluate(e=>e.scrollTop=e.scrollHeight);await page.waitForFunction(()=>document.querySelector('.track-row:last-child .row-art img'));assert(await page.evaluate(()=>queueArtCache.size<=50&&prefetched.size<=6));
  await tap('#tab-player');await page.waitForFunction(()=>view==='player'&&!nav);s.playing=true;s.progress=47;await page.evaluate(()=>tick(true));
  await shell('input','keyevent','KEYCODE_VOLUME_UP');await wait(()=>s.volume===55,'Hardware volume');pass('Hardware volume key reaches Mac as volume=55');
  const media=()=>shell('dumpsys','media_session');await wait(async()=>{const m=await media();return m.includes(pkg)&&m.includes('active=true');},'Native MediaSession');
  assert(/REMOTE|volumeType=2/.test(await media()));pass('Native remote MediaSession active with metadata');
  const originTime=await page.evaluate(()=>performance.timeOrigin);await shell('input','keyevent','KEYCODE_HOME');await sleep(1800);const start=s.requests.length;await sleep(17000);const background=s.requests.slice(start);
  assert.equal(background.filter(r=>!r.native).length,0);const native=background.filter(r=>r.native&&r.path==='/api/status');assert(native.length>=1&&native.length<=2);pass('17 seconds in background: zero WebView requests; bounded native polling');
  // Address the remote session directly. Global media-key dispatch can select a
  // different local-audio session; MusicFlow intentionally emits no local audio.
  const monitor=require('node:child_process').spawn(adbPath,[...adbPrefix,'shell','cmd media_session monitor '+quote('MusicFlow remote')]);
  let monitorText='';monitor.stdout.on('data',d=>monitorText+=d);monitor.stderr.on('data',d=>monitorText+=d);
  try{
   await wait(()=>monitorText.includes('Monitoring session'),'Session controller monitor');
   monitor.stdin.write('pause\n');await wait(()=>!s.playing,'System pause');assert.equal(s.progress,47);monitor.stdin.write('play\n');await wait(()=>s.playing,'System play');
   before=s.commands.length;monitor.stdin.write('previous\n');await wait(()=>s.commands.length===before+1,'System previous');assert.equal(s.commands.at(-1).action,'previous');pass('System MediaController play/pause/previous reach the remote session');
  }finally{monitor.stdin.end('q\n');monitor.kill();}
  await shell('cmd','statusbar','expand-notifications');await sleep(600);await shot('04-android-system-player');await shell('cmd','statusbar','collapse');
  await shell('input','keyevent','KEYCODE_SLEEP');before=s.volume;await shell('input','keyevent','KEYCODE_VOLUME_UP');await wait(()=>s.volume===before+5,'Screen-off remote volume');pass('Screen-off volume reaches the remote session');
  await shell('input','keyevent','KEYCODE_WAKEUP');await shell('wm','dismiss-keyguard');await shell('am','start','-W','-n',activity,'-a','android.intent.action.MAIN','-f','0x24000000');
  await page.waitForFunction(()=>!pending&&currentTrack.id==='106');assert.equal(await page.evaluate(()=>performance.timeOrigin),originTime);assert.equal((await shell('pidof',pkg)).trim(),pid);await shot('05-android-reentry');pass('Notification-style reentry preserves WebView/process and refreshes current track');
  assert.deepEqual(errors,[]);const log=await shell('logcat','-d','-s','AndroidRuntime:E');assert(!log.includes('FATAL EXCEPTION'));
  fs.writeFileSync(path.join(output,'android-results.json'),JSON.stringify({sdk,package:pkg,physicalPixelTested:false,checks,geometry,backgroundWebViewRequests:0,backgroundNativeRequests:native.length,errors},null,2)+'\n');
 }catch(e){try{await shot('android-failure');if(page)fs.writeFileSync(path.join(output,'failure-state.json'),JSON.stringify(await page.evaluate(()=>({title:document.getElementById('title')?.textContent,pending,artKey,displayedArtKey,online,track:currentTrack,guard:window.__mfArtworkV3,events:window.__events,touchTrace:window.__mfTouchTrace,ratio:devicePixelRatio,buttons:[...document.querySelectorAll('.buttons button')].map(e=>({action:e.dataset.action,id:e.id,rect:e.getBoundingClientRect().toJSON(),disabled:e.disabled})),errors:document.getElementById('result')?.textContent})),null,2));}catch{}throw e;}
 finally{if(browser)await browser.close();if(forward)await adb('forward','--remove','tcp:'+forward);await shell('am','force-stop',pkg);await new Promise(ok=>fixture.server.close(ok));}
})().catch(e=>{console.error(e);process.exitCode=1;});
