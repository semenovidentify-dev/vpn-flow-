const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),cp=require('node:child_process');
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const {createServer,KEY}=require('./real_ui_server.cjs');
const repo=path.resolve(__dirname,'../..'),out=path.resolve(process.env.MF_TEST_OUTPUT||'musicflow-screenshots');fs.mkdirSync(out,{recursive:true});
const javaPath='musicflow-android/app/src/main/java/media/musicflow/remote/NativePlayerScript.java';
function scripts(text){return [...text.matchAll(/static final String (\w+) = """\n([\s\S]*?)\n""";/g)].map(m=>({name:m[1],code:m[2].replace(/\\\\/g,'\\')}));}
const current=scripts(cp.execFileSync('git',['show','afa70c93e8959a9bb934fa859bc3607e64b08333:'+javaPath],{cwd:repo,encoding:'utf8'}));
const candidate=scripts(fs.readFileSync(path.join(repo,javaPath),'utf8'));
const layout=()=>{const h=document.documentElement;for(const [k,v] of Object.entries({'--shell-top':'48px','--bottom-space':'36px','--shell-gutter':'22px','--shell-width':'min(460px,max(200px,calc(100dvh - 398px)))'}))h.style.setProperty(k,v);document.querySelector('.volume').style.display='none';document.querySelector('.track').style.paddingTop='clamp(10px,calc(28px + (100dvh - 800px)*.12),36px)';document.querySelector('.timeline').style.marginTop='clamp(6px,calc(18px + (100dvh - 800px)*.08),26px)';};
async function gesture(page,direction=1,duration=220){const box=await page.locator('#swipe-cover').boundingBox();const cdp=await page.context().newCDPSession(page);const x=box.x+box.width*(direction===1?.78:.22),y=box.y+box.height*.52;const point=(x)=>({x,y,id:1});await cdp.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[point(x)]});for(let i=1;i<=8;i++){await page.waitForTimeout(duration/8);await cdp.send('Input.dispatchTouchEvent',{type:'touchMove',touchPoints:[point(x-direction*box.width*.55*i/8)]});}await cdp.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});await cdp.detach();}
async function probe(page){await page.evaluate(()=>{window.__audit={frames:[],hidden:0,ambientHidden:0,ambientLoads:[],coverLoads:[],last:0,run:true};const a=window.__audit;document.getElementById('cover').addEventListener('load',()=>a.coverLoads.push(performance.now()));document.getElementById('ambient-cover').addEventListener('load',()=>a.ambientLoads.push(performance.now()));function frame(t){if(!a.run)return;if(a.last)a.frames.push(t-a.last);a.last=t;if(document.getElementById('cover').hidden)a.hidden++;if(!(document.getElementById('mf-native-ambient')&&!document.getElementById('mf-native-ambient').hidden)&&document.getElementById('ambient-cover').hidden)a.ambientHidden++;requestAnimationFrame(frame);}requestAnimationFrame(frame);});}
async function summary(page){return page.evaluate(()=>{const a=window.__audit;a.run=false;const sorted=a.frames.slice().sort((x,y)=>x-y);return {medianMs:sorted[Math.floor(sorted.length*.5)],p95Ms:sorted[Math.floor(sorted.length*.95)],frames:sorted.length,longFrames:a.frames.filter(n=>n>25).length,coverHiddenFrames:a.hidden,ambientHiddenFrames:a.ambientHidden};});}
(async()=>{
 const fixture=createServer();await new Promise(ok=>fixture.server.listen(0,'127.0.0.1',ok));const origin='http://127.0.0.1:'+fixture.server.address().port;
 const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||undefined,headless:true});const report={environment:'Desktop Chromium, actual packaged Mac 0.38.1 assets; synthetic HTTP backend. Frame intervals are not Pixel GPU FPS.',results:[]};
 try{
  for(const [name,patches] of [['work-0.1.7',[]],['android-0.1.14',current],['candidate',candidate]]){
   const context=await browser.newContext({viewport:{width:412,height:915},deviceScaleFactor:1,hasTouch:true,isMobile:true});const page=await context.newPage();const errors=[];page.on('pageerror',e=>errors.push(String(e)));const s=fixture.state;
   Object.assign(s,{index:8,playing:true,progress:47,missing:false,requests:[],commands:[],result:{},delay:0,delays:{[fixture.tracks[9].cover]:900}});
   await page.goto(origin+'/?native=1#'+KEY);if(patches.length){await page.evaluate(layout);for(const p of patches)await page.evaluate(p.code);}
   await page.waitForFunction(()=>displayedArtKey===currentTrack.cover&&prefetchJobs.size>0);
   await probe(page);const before=Date.now();await gesture(page,1);
   await page.waitForFunction(()=>currentTrack.id==='109'&&displayedArtKey===currentTrack.cover&&!coverHandoff&&!pending);
   await page.waitForFunction(()=>!document.getElementById('ambient-cover').hidden||(document.getElementById('mf-native-ambient')&&!document.getElementById('mf-native-ambient').hidden));
   await page.waitForTimeout(100);
   const metrics=await summary(page),target=fixture.tracks[9].cover,reqs=s.requests.filter(r=>r.src===target&&!r.native);
   const cold={...metrics,gestureToVisibleMs:Date.now()-before,targetRequests:reqs.map(r=>r.path),commands:s.commands.map(c=>c.action)};
   assert.deepEqual(cold.commands,['next']);
   await page.waitForFunction(()=>prefetched.has(library[8].cover));
   s.requests=[];s.commands=[];await probe(page);const warmStart=Date.now();await gesture(page,-1);await page.waitForFunction(()=>currentTrack.id==='108'&&displayedArtKey===currentTrack.cover&&!coverHandoff&&!pending);await page.waitForTimeout(100);
   const warm={...await summary(page),gestureToVisibleMs:Date.now()-warmStart,targetRequests:s.requests.filter(r=>r.src===fixture.tracks[8].cover&&!r.native).length,commands:s.commands.map(c=>c.action)};
   assert.deepEqual(warm.commands,['previous']);
   const row={name,cold,warm,errors};report.results.push(row);console.log(JSON.stringify(row));
   if(name==='candidate'&&process.env.MF_ASSERT_FIXED==='1'){
    assert.equal(cold.targetRequests.length,1,'in-flight neighbor request must be shared without a second cover fetch');
    assert.equal(cold.coverHiddenFrames,0,'retain a decoded cover while loading');assert.equal(cold.ambientHiddenFrames,0,'continuous ambient');
    assert.equal(warm.targetRequests,0,'warm reverse swipe reuses cover');
    // A status response during a held gesture may change metadata, but must not
    // launch artwork work or replace the already decoded cover under the finger.
    await page.waitForFunction(()=>prefetchJobs.size===0);
    const box=await page.locator('#swipe-cover').boundingBox(),cdp=await context.newCDPSession(page);
    const point={x:box.x+box.width*.6,y:box.y+box.height*.5,id:1};
    await cdp.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[point]});
    const held=await page.evaluate(()=>artObject);s.requests=[];s.commands=[];s.index=24;
    await page.evaluate(()=>tick(true));await page.waitForTimeout(200);
    assert.equal(s.requests.filter(r=>r.path.startsWith('/api/cover')).length,0,'no new cover requests during touch');
    assert.equal(await page.evaluate(()=>artObject),held);
    await cdp.send('Input.dispatchTouchEvent',{type:'touchCancel',touchPoints:[]});await cdp.detach();
    await page.waitForFunction(()=>displayedArtKey===library[24].cover);assert.equal(s.commands.length,0,'cancelled touch sends no command');
    // Slow obsolete images must never win over a newer status/selection.
    s.delays[fixture.tracks[17].cover]=700;s.index=17;await page.evaluate(()=>tick(true));
    s.index=20;await page.evaluate(()=>tick(true));await page.waitForFunction(()=>displayedArtKey===library[20].cover);
    const newest=await page.evaluate(()=>artObject);await page.waitForTimeout(850);
    assert.equal(await page.evaluate(()=>artObject),newest);assert.equal(await page.evaluate(()=>displayedArtKey===currentTrack.cover),true);
    row.additionalChecks=['held touch starts no cover requests','cancelled touch sends no command','obsolete slow image cannot replace newer track'];
    s.progress=47;s.playing=true;await page.evaluate(()=>tick(true));await page.locator('[data-action=toggle]').click();await page.waitForFunction(()=>!pending&&!timeline.playing);s.progress=0;await page.evaluate(()=>tick(true));assert(await page.evaluate(()=>timeline.position>=47));
    await page.evaluate(()=>command('seek',0));await page.waitForFunction(()=>!pending);assert.equal(await page.evaluate(()=>timeline.position),0);
    s.progress=85;await page.evaluate(()=>tick(true));await page.locator('#lyrics').click();await page.waitForFunction(()=>view==='lyrics'&&!nav);assert.equal(await page.locator('.lyric-line.active').textContent(),'Мы идём навстречу новому рассвету');await page.screenshot({path:path.join(out,'browser-lyrics.png')});
    await page.locator('#lyrics-close').click();await page.waitForFunction(()=>view==='player'&&!nav);
    await page.locator('#tab-library').click();await page.waitForFunction(()=>view==='queue'&&!nav);await page.waitForFunction(()=>document.querySelectorAll('.row-art img').length>=6);await page.screenshot({path:path.join(out,'browser-queue.png')});
    await page.locator('#track-list').evaluate(e=>e.scrollTop=e.scrollHeight);await page.waitForFunction(()=>document.querySelector('.track-row:last-child .row-art img'));assert(await page.evaluate(()=>queueArtCache.size<=50&&prefetched.size<=6));
    await page.locator('#tab-player').click();await page.waitForFunction(()=>view==='player'&&!nav);
    for(const [w,h] of [[412,915],[393,852],[360,800],[393,780],[360,640]]){
     await page.setViewportSize({width:w,height:h});const rects=await page.evaluate(()=>{const b=document.querySelector('.buttons'),r=e=>{const x=e.getBoundingClientRect();return {x:x.x,y:x.y,width:x.width,height:x.height,bottom:x.bottom}};return {p:r(b.querySelector('.primary')),prev:r(b.querySelector('[data-action=previous]')),next:r(b.querySelector('[data-action=next]')),repeat:r(document.getElementById('repeat')),lyrics:r(document.getElementById('lyrics')),border:getComputedStyle(b.querySelector('.primary')).borderTopWidth,filter:getComputedStyle(b.querySelector('.primary')).backdropFilter};});
     assert(rects.repeat.y>=rects.p.bottom&&rects.lyrics.y>=rects.p.bottom);assert(rects.repeat.width>=48&&rects.prev.width>=48);assert(rects.lyrics.bottom<=h-20);assert(Math.abs(rects.p.x+rects.p.width/2-(rects.repeat.x+rects.repeat.width/2+rects.lyrics.x+rects.lyrics.width/2)/2)<1);assert.equal(rects.border,'0px');assert.equal(rects.filter,'none');
     await page.screenshot({path:path.join(out,'browser-player-'+w+'x'+h+'.png')});
    }
    assert.deepEqual(errors,[]);row.additionalChecks.push('pause and explicit seek zero','lyrics active line','visible queue artwork and bounded cache','five real-UI viewports');
   }
   await context.close();
  }
  // Independent Mac resource candidate: same-origin CSS, no injected style tag,
  // strict style-src. It models the observed old-design symptom without assuming
  // the live Mac CSP or claiming that the installed Mac binary has changed.
  if(process.env.MF_ASSERT_FIXED==='1'){
   const strict=createServer({staticMacLayout:true,strictStyle:true});
   await new Promise(ok=>strict.server.listen(0,'127.0.0.1',ok));
   const context=await browser.newContext({viewport:{width:412,height:915},deviceScaleFactor:1,hasTouch:true,isMobile:true});
   try{
    const page=await context.newPage();
    const response=await page.goto('http://127.0.0.1:'+strict.server.address().port+'/?native=1#'+KEY);
    assert(response&&!response.headers()['content-security-policy'].includes('unsafe-inline'));
    await page.evaluate(layout); // emulate native insets, not layout stylesheet injection
    await page.waitForFunction(()=>displayedArtKey===currentTrack.cover&&!!displayedArtKey);
    assert.equal(await page.locator('#mf-native-controls').count(),0);
    for(const [w,h] of [[412,915],[360,640]]){
     await page.setViewportSize({width:w,height:h});
     const geometry=await page.evaluate(()=>{const r=e=>{const x=e.getBoundingClientRect();return {x:x.x,y:x.y,w:x.width,bottom:x.bottom};};const p=document.querySelector('.buttons .primary');return {p:r(p),repeat:r(document.getElementById('repeat')),lyrics:r(document.getElementById('lyrics')),border:getComputedStyle(p).borderTopWidth,grid:getComputedStyle(document.querySelector('.buttons')).display};});
     assert.equal(geometry.grid,'grid');assert.equal(geometry.border,'0px');assert(geometry.repeat.y>=geometry.p.bottom&&geometry.lyrics.y>=geometry.p.bottom);assert(geometry.repeat.w>=48&&geometry.lyrics.w>=48);assert(Math.abs(geometry.p.x+geometry.p.w/2-(geometry.repeat.x+geometry.repeat.w/2+geometry.lyrics.x+geometry.lyrics.w/2)/2)<1);
     await page.screenshot({path:path.join(out,'mac-static-layout-'+w+'x'+h+'.png')});
    }
    report.macStaticLayout={strictStyleCsp:true,injectedStyle:false,viewports:[[412,915],[360,640]],result:'passed (synthetic server with verified Mac assets)'};
   }finally{await context.close();await new Promise(ok=>strict.server.close(ok));}
  }
 }finally{fs.writeFileSync(path.join(out,'browser-comparison.json'),JSON.stringify(report,null,2)+'\n');await browser.close();await new Promise(ok=>fixture.server.close(ok));}
})().catch(e=>{console.error(e);process.exitCode=1;});
