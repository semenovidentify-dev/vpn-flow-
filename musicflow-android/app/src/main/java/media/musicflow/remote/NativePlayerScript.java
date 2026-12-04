package media.musicflow.remote;

/** Android-only presentation guards for the paired Mac web interface. No new playback commands. */
final class NativePlayerScript {
    private NativePlayerScript(){}
    // Static CSS only; no animated optical filters or new DOM event handlers.
    static final String CONTROL_LAYOUT = """
(function(){
 if(document.getElementById('mf-native-controls'))return;
 const style=document.createElement('style');style.id='mf-native-controls';
 style.textContent=`
html #player-screen .buttons{display:grid;grid-template-columns:repeat(2,minmax(0,1fr)) repeat(2,minmax(48px,1fr)) repeat(2,minmax(0,1fr));grid-template-rows:auto 48px;grid-auto-flow:row;gap:clamp(8px,2dvh,20px) 0;align-content:center;align-items:center;justify-items:center;min-height:0;flex-shrink:0;padding:0!important;margin:auto 0!important}
html #player-screen .buttons [data-action=previous]{grid-area:1/1/2/3}
html #player-screen .buttons .primary{grid-area:1/3/2/5;width:84px;height:84px;border-radius:50%;border:0;background:radial-gradient(ellipse at 29% 14%,#fff5ed40,transparent 58%),linear-gradient(150deg,#ff926bb3,#ff563f80 65%,#df523c70);box-shadow:none;backdrop-filter:none;-webkit-backdrop-filter:none;color:#fff}
html #player-screen .buttons .primary::before,html #player-screen .buttons .primary::after{display:none}
html #player-screen .buttons [data-action=next]{grid-area:1/5/2/7}
html #player-screen .buttons #repeat{grid-area:2/3/3/4}
html #player-screen .buttons #lyrics{grid-area:2/4/3/5}
html #player-screen .buttons #repeat,html #player-screen .buttons #lyrics{width:48px;height:48px;justify-content:center;align-items:center;color:#ffffffc9}
html #player-screen .buttons #repeat.active{color:#ffb19c}
html #player-screen .buttons [data-action=previous],html #player-screen .buttons [data-action=next]{width:64px;height:64px}
html #player-screen .buttons [data-action=previous] svg,html #player-screen .buttons [data-action=next] svg{width:46px;height:46px;filter:none;color:rgba(255,255,255,.72)}
html #player-screen .buttons .primary svg{width:48px;height:48px;filter:none}
@media(max-height:780px){html #player-screen .buttons .primary{width:72px;height:72px}html #player-screen .buttons{row-gap:8px}html #player-screen .buttons .primary svg{width:42px;height:42px}}
@media(max-height:690px){html #player-screen .buttons .primary{width:64px;height:64px}html #player-screen .buttons [data-action=previous],html #player-screen .buttons [data-action=next]{width:48px;height:48px}html #player-screen .buttons [data-action=previous] svg,html #player-screen .buttons [data-action=next] svg{width:36px;height:36px}html #player-screen .buttons{row-gap:4px}}
`;
 document.head.appendChild(style);
})();
""";
    static final String VISUAL_GUARD = """
(function(){
 if(window.__mfVisualV2||typeof updateTimeline!=='function'||typeof command!=='function')return;
 window.__mfVisualV2=true;
 const baseTimeline=updateTimeline,baseCommand=command;
 const resuming=()=>Number.isFinite(window.__mfResumeAt)&&Date.now()-window.__mfResumeAt<2500;
 if(typeof setText==='function'){const originalText=setText;setText=function(id,value){if(resuming()&&typeof artObject!=='undefined'&&artObject&&((id==='title'&&value==='Яндекс Музыка')||(id==='artist'&&value==='Выбери любимый трек')))return;return originalText(id,value);};}
 let hold=null;
 const validTrack=t=>t&&(t.id||(t.title&&t.artist))?trackIdentity(t):'';
 const resetAction=a=>['seek','previous','next','select_track'].includes(a);
 const positionNow=()=>Number.isFinite(timeline.position)?Math.min(timeline.duration||Infinity, timeline.position+(timeline.playing?Math.max(0,Date.now()-timeline.at)/1000:0)):null;
 command=function(action,value){
  if(online&&!pending){
   if(resetAction(action))hold=null;
   else if((action==='toggle'&&timeline.playing)||action==='pause'){
    const p=positionNow();if(timeline.track&&Number.isFinite(p)){hold={key:timeline.track,p,until:Date.now()+10000,confirmed:false};timeline={...timeline,position:p,playing:false,at:Date.now()};drawTimeline();}
   }else if(action==='play'||action==='toggle')hold=null;
  }
  return baseCommand(action,value);
 };
 updateTimeline=function(s){
  const key=validTrack(s.track),same=online&&!!key&&key===timeline.track,now=Date.now();
  if(resuming()&&!key&&timeline.track&&Number.isFinite(timeline.position))return;
  if(!online||resetAction(pendingAction)||(key&&hold&&key!==hold.key))hold=null;
  if(!hold&&same&&timeline.playing&&s.playing===false){const p=positionNow();if(p>0.2)hold={key,p,until:now+10000,confirmed:false};}
  if(hold&&online&&!resetAction(pendingAction)&&(key===hold.key||(!key&&!s.track?.title))){
   const pausePending=pendingAction==='toggle'||pendingAction==='pause';
   if(s.playing===false){
    const p=s.progress;
    if(Number.isFinite(p)&&p>0.2){hold.p=p;hold.confirmed=true;}
    if(!Number.isFinite(p)||p<=0.2){
     hold.confirmed=true;
     return baseTimeline({...s,track:key?s.track:{id:hold.key},progress:hold.p,playing:false});
    }
   }else if((pausePending||s.playing!==true)&&!hold.confirmed&&now<hold.until){
    return baseTimeline({...s,track:key?s.track:{id:hold.key},progress:hold.p,playing:false});
   }else if(s.playing===true||now>=hold.until)hold=null;
  }
  return baseTimeline(s);
 };
})();
""";
    // Shares the Mac UI's cache and gesture handlers. Never sends a playback command.
    static final String ARTWORK_PIPELINE = """
(function(){
 if(window.__mfArtworkV3||typeof artwork!=='function'||typeof prefetchCover!=='function'||typeof coverBlob!=='function')return;
 window.__mfArtworkV3=true;
 const cover=$('cover'),surface=$('swipe-cover'),ambient=$('ambient-cover');
 const legacy={key:artKey,generation:artGen};
 let wanted=artKey,loading=null,dragId=null,deferred,waiters=[];
 const idle=()=>dragId===null?Promise.resolve():new Promise(resolve=>waiters.push(resolve));
 const resuming=()=>Number.isFinite(window.__mfResumeAt)&&Date.now()-window.__mfResumeAt<2500;
 const publicCover=src=>{try{const u=new URL(src);return u.protocol==='https:'&&['music-avatars.music.yandex.net','avatars.yandex.net','avatars.mds.yandex.net'].includes(u.hostname);}catch{return false;}};
 const retained=url=>[...prefetched.values()].some(entry=>entry.url===url);
 // Keep a 64px raster on the compositor instead of PNG -> base64 -> Blob -> decode.
 // The real Mac img remains available as a fallback on older WebViews.
 const baseAmbient=ambientArtwork,canvas=document.createElement('canvas');
 canvas.id='mf-native-ambient';canvas.width=canvas.height=64;canvas.hidden=true;canvas.setAttribute('aria-hidden','true');
 canvas.style.cssText='width:100%;height:100%;object-fit:cover;opacity:1;transform:scale(1.48);filter:none';
 const ctx=canvas.getContext('2d');
 if(ctx&&'filter' in ctx)ambient.after(canvas);
 ambientArtwork=function(img,fallback){
  if(!ctx||!('filter' in ctx)){baseAmbient(img,fallback);return;}
  try{
   const entry=prefetched.get(displayedArtKey);
   let raster=entry?.raster;
   if(!raster){raster=document.createElement('canvas');raster.width=raster.height=64;const c=raster.getContext('2d');c.filter='blur(3px) saturate(1.62)';c.drawImage(img,-10,-10,84,84);if(entry)entry.raster=raster;}
   ctx.clearRect(0,0,64,64);ctx.drawImage(raster,0,0);
   canvas.hidden=false;ambient.hidden=true;
   if(ambientObject){URL.revokeObjectURL(ambientObject);ambientObject='';}
  }catch{if(canvas.hidden)baseAmbient(img,fallback);}
 };
 trimPrefetch=function(){
  while(prefetched.size>6){
   const key=[...prefetched.keys()].find(k=>k!==displayedArtKey&&k!==wanted);
   if(key===undefined)break;
   URL.revokeObjectURL(prefetched.get(key).url);prefetched.delete(key);
  }
  while(prefetchRetry.size>12)prefetchRetry.delete(prefetchRetry.keys().next().value);
 };
 async function decoded(entry){
  if(entry.image)return entry;
  if(!entry.decoding)entry.decoding=(async()=>{await idle();const image=new Image();image.src=entry.url;await image.decode();entry.image=image;return entry;})();
  return entry.decoding;
 }
 async function acquire(src){
  if(prefetched.has(src))return decoded(prefetched.get(src));
  if(prefetchJobs.has(src)){await prefetchJobs.get(src);return prefetched.has(src)?decoded(prefetched.get(src)):null;}
  if(document.hidden||dragId!==null||(prefetchRetry.get(src)||0)>Date.now())return null;
  const controller=new AbortController();coverControllers.add(controller);
  const timer=setTimeout(()=>controller.abort(),5000);
  const job=(async()=>{
   let url='';
   try{
    let blob;
    if(publicCover(src))blob=await coverBlob(src,controller.signal);
    else{
     const r=await fetch('/api/cover',{headers:{Authorization:'Bearer '+token,'X-MusicFlow-Cover-Key':encodeURIComponent(src)},signal:controller.signal});
     if(!r.ok||!(r.headers.get('Content-Type')||'').toLowerCase().startsWith('image/'))throw Error('cover');
     blob=await r.blob();if(blob.size>2097152)throw Error('size');
    }
    await idle();if(controller.signal.aborted||document.hidden)return null;
    url=URL.createObjectURL(blob);const entry=await decoded({blob,url});
    await idle();if(controller.signal.aborted||document.hidden)return null;
    prefetched.set(src,entry);url='';trimPrefetch();return entry;
   }catch{if(!document.hidden)prefetchRetry.set(src,Date.now()+1800);return null;}
   finally{if(url)URL.revokeObjectURL(url);clearTimeout(timer);coverControllers.delete(controller);prefetchJobs.delete(src);updateQueueArt();}
  })();
  prefetchJobs.set(src,job);return job;
 }
 prefetchCover=function(src){
  if(document.hidden||dragId!==null||nav||!token||!online||!publicCover(src)||prefetched.has(src)||prefetchJobs.has(src)||prefetchJobs.size+queueArtJobs.size>=2)return;
  acquire(src).catch(()=>{});
 };
 const pump=pumpQueueArt;
 pumpQueueArt=function(){if(dragId===null)return pump();};
 artwork=function(src){
  src=typeof src==='string'?src:'';
  if(!src&&resuming()&&artObject&&displayedArtKey)return;
  if(dragId!==null){deferred=src;return;}
  if(src&&src===displayedArtKey){wanted=src;artKey=src;maybeFinishCover();return;}
  // Let the first already-running Mac artwork request finish; invalidate it only
  // when the selected track changes. No duplicate request at injection time.
  if(src&&src===legacy.key&&artKey===src&&artGen===legacy.generation&&!artObject)return;
  if(src===wanted&&loading)return loading;
  wanted=src;artKey=src;const revision=++artGen;
  if(!src||!token){cover.hidden=true;ambient.hidden=true;canvas.hidden=true;displayedArtKey='';if(artObject&&!retained(artObject))URL.revokeObjectURL(artObject);artObject='';if(ambientObject)URL.revokeObjectURL(ambientObject);ambientObject='';coverHandoff?.finish();return;}
  loading=(async()=>{
   try{
    const entry=await acquire(src);await idle();
    if(revision!==artGen||wanted!==src||document.hidden)return;
    if(!entry){artKey='';return;}
    const old=artObject;artObject=entry.url;displayedArtKey=src;
    cover.title='';cover.src=entry.url;cover.hidden=false;
    shadeArtwork(entry.image);ambientArtwork(entry.image,entry.url);
    if(old&&old!==entry.url&&!retained(old))URL.revokeObjectURL(old);
    maybeFinishCover();updateQueueArt();prefetchNeighbors();trimPrefetch();
   }catch{if(revision===artGen)artKey='';}
   finally{if(revision===artGen)loading=null;}
  })();
  return loading;
 };
 function release(e){
  if(dragId===null||(e?.pointerId!==undefined&&e.pointerId!==dragId))return;
  dragId=null;
  // Original pointerup chooses the command first. This microtask only resumes art.
  queueMicrotask(()=>{const waiting=waiters;waiters=[];for(const done of waiting)done();if(deferred!==undefined){const src=deferred;deferred=undefined;artwork(src);}if(!document.hidden){prefetchNeighbors();pumpQueueArt();}});
 }
 surface.addEventListener('pointerdown',e=>{if(e.isPrimary&&online&&!pending)dragId=e.pointerId;},{capture:true,passive:true});
 for(const name of ['pointerup','pointercancel','lostpointercapture'])surface.addEventListener(name,release,{capture:true,passive:true});
 document.addEventListener('visibilitychange',()=>{if(document.hidden)release();});
 if(artObject&&cover.complete&&cover.naturalWidth)ambientArtwork(cover,artObject);
})();
""";
}
