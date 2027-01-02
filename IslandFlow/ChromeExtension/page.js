(() => {
  "use strict";
  if(!["music.yandex.ru","music.yandex.com"].includes(location.hostname)||location.protocol!=="https:")return;
  const E="islandflow:media:0", C="islandflow:command:0";
  let lastMedia=null,lastSent=0,lastSignature="",timer=null,hidden=false,finished=null;
  const clean=x=>typeof x==="string"?x.trim().replace(/[\x00-\x1f\x7f]/g," ").slice(0,250):"";
  const finite=x=>Number.isFinite(x)&&x>=0?x:null;
  // The actual Media Session position is supplied by the site itself, including
  // detached audio elements / WebAudio. Wrap only documented MediaSession
  // methods at document_start. Preserve original receiver, errors and return.
  let sessionPosition=null;
  const handlers=new Map();
  const native=navigator.mediaSession;
  try {
    if(native && typeof native.setPositionState==="function"){
      const original=native.setPositionState;
      native.setPositionState=function(state){
        const result=Reflect.apply(original,this,arguments);
        if(this===native){
          if(state && Number.isFinite(state.duration) && state.duration>0 && state.duration<=359999 &&
              Number.isFinite(state.position??0) && (state.position??0)>=0 && (state.position??0)<=state.duration &&
              Number.isFinite(state.playbackRate??1) && (state.playbackRate??1)>0){
            sessionPosition={duration:state.duration,position:state.position??0,rate:state.playbackRate??1,
              at:performance.now(),title:clean(native.metadata?.title),artist:clean(native.metadata?.artist),playing:native.playbackState==="playing"};
          } else sessionPosition=null;
          queueMicrotask(()=>send());
        }
        return result;
      };
    }
    if(native && typeof native.setActionHandler==="function"){
      const original=native.setActionHandler;
      native.setActionHandler=function(action,listener){
        const result=Reflect.apply(original,this,arguments);
        if(this===native && ["play","pause","previoustrack","nexttrack","seekto"].includes(action)){
          if(typeof listener==="function")handlers.set(action,listener);else handlers.delete(action);
        }
        return result;
      };
    }
  } catch{}
  function reportedPosition(title,artist,playing){
    const p=sessionPosition;
    // Never use position for a different title or artist. A page may stop
    // publishing it; do not extend stale samples indefinitely.
    if(!p||p.title!==title||p.artist!==artist||p.playing!==playing||performance.now()-p.at>60000)return null;
    return {duration:p.duration,position:Math.min(p.duration,p.position+(playing?Math.max(0,performance.now()-p.at)/1000*p.rate:0))};
  }
  // Many web players create their Audio() instance without mounting it in
  // the DOM. Capture the element only when the page itself invokes play().
  // Keep a small set of weak references; native play/pause and event delivery
  // remain unchanged. No private player APIs, stream URLs, or audio data read.
  const tracked=[];
  const observed=new WeakSet();
  function trackElement(m){
    if(!(m instanceof HTMLMediaElement)||observed.has(m))return;
    observed.add(m);tracked.push(new WeakRef(m));if(tracked.length>12)tracked.shift();
    for(const name of ["play","playing","pause","ended","loadedmetadata","durationchange","seeked"])
      m.addEventListener(name,()=>{
        if(m.isConnected)return; // document listeners already cover this element
        if(name==="ended"&&m===lastMedia){
          const meta=navigator.mediaSession?.metadata;
          finished={title:clean(meta?.title),artist:clean(meta?.artist)};lastMedia=null;
        }else if(name==="play"||name==="playing"||name==="loadedmetadata")finished=null;
        send(name==="seeked");
      });
  }
  try{
    const original=HTMLMediaElement.prototype.play;
    HTMLMediaElement.prototype.play=function(){trackElement(this);return Reflect.apply(original,this,arguments)};
  }catch{}
  function media(){
    const items=[...new Set([...document.querySelectorAll("audio,video"),...tracked.map(x=>x.deref()).filter(Boolean)])].filter(m=>!m.ended&&(m.readyState>0||!m.paused));
    const active=items.filter(m=>!m.paused);
    if(active.length===1)return lastMedia=active[0];
    if(active.length>1)return null;
    if(items.length===1)return lastMedia=items[0];
    if(lastMedia && items.includes(lastMedia) && lastMedia.paused)return lastMedia;
    return null;
  }

  // Local page controls only. Never invoke a private player, synthesize keys,
  // guess CSS hashes, or click a similarly named button outside the transport.
  const labels={
    previous:["предыдущий трек","предыдущая песня","previous track","previous song"],
    next:["следующий трек","следующая песня","next track","next song"],
    toggle:["пауза","продолжить","воспроизвести","воспроизведение","play","pause","resume"]
  };
  function accessibleName(el){
    const ref=el.getAttribute("aria-labelledby");
    const linked=ref?.split(/\s+/).slice(0,6).map(id=>document.getElementById(id)?.textContent||"").join(" ");
    return clean(linked||el.getAttribute("aria-label")||el.title||el.textContent).toLowerCase();
  }
  function canSeek(m,sec){
    if(!m || !Number.isFinite(m.duration)||m.duration<=0||m.duration>359999||m.ended)return false;
    const r=m.seekable;
    if(!r?.length)return false;
    // Only expose a continuous on-demand timeline. Do not guess at live/DVR windows.
    const a=r.start(0),b=r.end(0);
    return r.length===1 && a<=0.01 && b>=m.duration-0.1 &&
      (sec===undefined||(Number.isFinite(sec)&&sec>=a&&sec<=b&&sec<m.duration));
  }
  function controls(){
    const roots=[...document.querySelectorAll('[data-test-id="PLAYERBAR"],[aria-label="Плеер"],[aria-label="Player"],[class*="PlayerBarDesktop_root__"]')];
    // Official accessibility guide identifies a player landmark, including
    // accessible names provided via aria-labelledby rather than aria-label.
    for(const root of document.querySelectorAll('section[aria-labelledby],[role="region"][aria-labelledby]')){
      const labelledBy=root.getAttribute?.("aria-labelledby");
      if(!labelledBy)continue;
      const label=clean(labelledBy.split(/\s+/).map(id=>document.getElementById(id)?.textContent||"").join(" ")).toLowerCase();
      if(["плеер","player"].includes(label))roots.push(root);
    }
    const found={};
    for(const root of roots){
      if(!root.querySelectorAll)continue;
      for(const b of root.querySelectorAll('button,[role="button"][aria-label],[role="button"][aria-labelledby]')){
        const label=accessibleName(b);
        const key=Object.keys(labels).find(k=>labels[k].includes(label));
        if(!key||b.form||b.disabled||b.closest('[inert],[hidden],[aria-hidden="true"],[aria-disabled="true"]')||
           !b.getClientRects().length||(typeof b.checkVisibility==="function"&&!b.checkVisibility({checkOpacity:true,checkVisibilityCSS:true})))continue;
        if(found[key]===undefined)found[key]=b;
        else if(found[key]!==b)found[key]=null;
      }
    }
    return found;
  }

  // Only an image already decoded on the page, exactly matching MediaMetadata.
  // Cross-origin canvas protection remains in force. No new resource loads.
  let cachedImage=null,cachedSrc="",cachedCover=null;
  function trustedArtwork(meta){
    for(const a of meta?.artwork?.slice(0,8)||[]){
      try{
        const u=new URL(a.src,location.href);
        if(u.protocol==="https:"&&["avatars.yandex.net","avatars.mds.yandex.net"].includes(u.hostname)&&
           !u.username&&!u.password&&!u.port&&!u.search&&!u.hash&&u.pathname.startsWith("/get-music-content/")&&u.href.length<=1024)return u.href;
      }catch{}
    }
    return null;
  }
  function cover(meta){
    const srcs=meta?.artwork?.slice(0,8).map(a=>a.src).filter(s=>s&&s.length<2048&&s.startsWith("https://"));
    if(!srcs?.length)return null;
    if(cachedImage?.isConnected&&cachedImage.currentSrc===cachedSrc&&srcs.includes(cachedSrc))return cachedCover;
    const image=Array.from(document.images).find(i=>i.complete&&i.naturalWidth&&srcs.includes(i.currentSrc));
    if(!image)return null;
    cachedImage=image;cachedSrc=image.currentSrc;cachedCover=null;
    try{
      const c=document.createElement("canvas");c.width=c.height=88;
      const side=Math.min(image.naturalWidth,image.naturalHeight);
      c.getContext("2d").drawImage(image,(image.naturalWidth-side)/2,(image.naturalHeight-side)/2,side,side,0,0,88,88);
      for(const q of [.72,.47,.29]){
        const b=c.toDataURL("image/jpeg",q).split(",")[1];
        if(b&&b.length<=2800){cachedCover=b;break}
      }
    }catch{}
    return cachedCover;
  }
  function state(){
    const session=navigator.mediaSession,meta=session?.metadata,m=media();
    const title=clean(meta?.title),artist=clean(meta?.artist);
    const playing=m?!m.paused:session?.playbackState==="playing";
    const stale=finished && finished.title===title && finished.artist===artist && (!m||m.paused);
    const has=Boolean(!stale && title&&(m||playing||session?.playbackState==="paused"));
    const buttons=has?controls():{};
    const reported=has?reportedPosition(title,artist,playing):null;
    const directDuration=m?finite(m.duration):null,directPosition=m?finite(m.currentTime):null;
    const direct=directDuration!==null&&directDuration>0&&directPosition!==null&&directPosition<=directDuration;
    const position=has?(direct?directPosition:reported?.position??null):null;
    const duration=has?(direct?directDuration:reported?.duration??null):null;
    const value={type:"state",title:has?title:"",artist:has?artist:"",playing:Boolean(has&&playing),
      position,duration,
      canSeek:Boolean(has&&(canSeek(m)||(reported&&handlers.has("seekto")))),
      canToggle:Boolean(has&&(m||buttons.toggle||handlers.has(playing?"pause":"play"))),
      canPrevious:Boolean(buttons.previous||(has&&handlers.has("previoustrack"))),
      canNext:Boolean(buttons.next||(has&&handlers.has("nexttrack")))};
    if(has){const art=cover(meta);if(art)value.art=art;else {const u=trustedArtwork(meta);if(u)value.artURL=u}}
    return {value,buttons,m};
  }
  function send(force=false,reply=null){
    if(hidden)return;
    const {value}=state();if(reply)value.reply=reply;
    const sig=JSON.stringify([value.title,value.artist,value.playing,value.canToggle,value.canSeek,value.canPrevious,value.canNext,value.duration,value.art,value.artURL]);
    const now=Date.now();
    if(force||sig!==lastSignature||value.title&&now-lastSent>=7000){
      lastSignature=sig;lastSent=now;
      window.dispatchEvent(new CustomEvent(E,{detail:JSON.stringify(value)}));
    }
    if(timer)clearTimeout(timer);
    // Media events are immediate. A sparse snapshot also covers changes to
    // MediaSession metadata (there is no metadatachange event).
    timer=setTimeout(()=>{timer=null;send()},8000);
  }
  for(const name of ["play","playing","pause","ended","loadedmetadata","durationchange","emptied"])
    document.addEventListener(name,e=>{
      if(name==="ended" && e.target===lastMedia){
        const meta=navigator.mediaSession?.metadata;
        finished={title:clean(meta?.title),artist:clean(meta?.artist)};
        lastMedia=null;
      }else if(name==="play"||name==="playing"||name==="loadedmetadata")finished=null;
      send();
    },true);
  document.addEventListener("seeked",()=>{if(Date.now()-lastSent>500)send(true)},true);
  window.addEventListener("pageshow",()=>{hidden=false;send(true)});
  window.addEventListener("pagehide",()=>{
    hidden=true;finished=null;cachedImage=null;cachedCover=null;cachedSrc="";lastMedia=null;sessionPosition=null;
    if(timer){clearTimeout(timer);timer=null}
    window.dispatchEvent(new CustomEvent(E,{detail:JSON.stringify({type:"state",title:"",artist:"",playing:false,position:null,duration:null,canToggle:false})}));
  });
  window.addEventListener(C,async e=>{
    let request;try{request=JSON.parse(e.detail)}catch{return}
    if(hidden||!request||(request.action!=="seek"&&!Object.hasOwn(labels,request.action))||typeof request.id!=="string"||request.id.length>64)return;
    const {value,buttons,m}=state(),before=value.title+"\n"+value.artist;
    const action=request.action;
    let ok=false;
    try{
      if(value.title&&request.title===value.title&&request.artist===value.artist){
        if(action==="seek"){
          if(!value.canSeek||typeof request.position!=="number"||!Number.isFinite(request.position)||request.position<0||request.position>=value.duration)return send(true,{id:request.id,ok:false});
          if(canSeek(m,request.position))m.currentTime=request.position;
          else if(handlers.has("seekto"))await handlers.get("seekto")({action:"seekto",seekTime:request.position});
          else return send(true,{id:request.id,ok:false});
        }else if(buttons[action])buttons[action].click();
        else if(action==="toggle"&&m){if(m.paused)await m.play();else m.pause()}
        else {
          const key=action==="toggle"?(value.playing?"pause":"play"):action==="previous"?"previoustrack":"nexttrack";
          const handler=handlers.get(key);if(!handler)return send(true,{id:request.id,ok:false});await handler({action:key});
        }
        // A click alone is not an ACK. Confirm a state/metadata change, bounded
        // to this one command. Never retry a toggle or a skip.
        for(const ms of [0,80,160,320,500,700]){
          if(ms)await new Promise(r=>setTimeout(r,ms));
          if(hidden)return;
          const after=state().value;
          if(action==="seek"){
            if(after.title+"\n"+after.artist!==before)break;
            if(!m?.seeking && after.position!=null&&Math.abs(after.position-request.position)<1.5){ok=true;break}
            continue;
          }
          if(after.title&&(action==="toggle"?after.playing!==value.playing:
               after.title+"\n"+after.artist!==before || (action==="previous"&&value.position>4&&after.position!=null&&after.position<2))){ok=true;break}
        }
      }
    }catch{}
    send(true,{id:request.id,ok});
  });
  window.addEventListener("islandflow:refresh:0",()=>send(true));
  if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",()=>send(true),{once:true});else send(true);
})();
