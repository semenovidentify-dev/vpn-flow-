(() => {
  "use strict";
  if(!["music.yandex.ru","music.yandex.com"].includes(location.hostname)||location.protocol!=="https:")return;
  const E="islandflow:media:0", C="islandflow:command:0";
  let lastMedia=null,lastSent=0,lastSignature="",timer=null,hidden=false;
  const clean=x=>typeof x==="string"?x.trim().replace(/[\x00-\x1f\x7f]/g," ").slice(0,250):"";
  const finite=x=>Number.isFinite(x)&&x>=0?x:null;
  function media(){
    const items=[...document.querySelectorAll("audio,video")].filter(m=>!m.ended&&(m.readyState>0||!m.paused));
    const active=items.filter(m=>!m.paused);
    if(active.length===1)return lastMedia=active[0];
    if(active.length>1)return null;
    if(items.length===1)return lastMedia=items[0];
    return null;
  }

  // Local page controls only. Never invoke a private player, synthesize keys,
  // guess CSS hashes, or click a similarly named button outside the transport.
  const labels={
    previous:["предыдущий трек","предыдущая песня","previous track","previous song"],
    next:["следующий трек","следующая песня","next track","next song"],
    toggle:["пауза","продолжить","воспроизвести","воспроизведение","play","pause","resume"]
  };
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
      for(const b of root.querySelectorAll("button[aria-label],button[title]")){
        const label=clean(b.getAttribute("aria-label")||b.title).toLowerCase();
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
  function cover(meta){
    const srcs=meta?.artwork?.slice(0,8).map(a=>a.src).filter(s=>s&&s.length<2048&&s.startsWith("https://"));
    if(!srcs?.length)return null;
    if(cachedImage?.isConnected&&cachedImage.currentSrc===cachedSrc&&srcs.includes(cachedSrc))return cachedCover;
    const image=Array.from(document.images).find(i=>i.complete&&i.naturalWidth&&srcs.includes(i.currentSrc));
    if(!image)return null;
    cachedImage=image;cachedSrc=image.currentSrc;cachedCover=null;
    try{
      const c=document.createElement("canvas");c.width=c.height=88;
      c.getContext("2d").drawImage(image,0,0,88,88);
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
    const has=Boolean(title&&(m||playing||session?.playbackState==="paused"));
    const buttons=has?controls():{};
    const value={type:"state",title:has?title:"",artist:has?artist:"",playing:Boolean(has&&playing),
      position:has&&m?finite(m.currentTime):null,duration:has&&m?finite(m.duration):null,
      canToggle:Boolean(has&&(m||buttons.toggle)),canPrevious:!!buttons.previous,canNext:!!buttons.next};
    if(has){const art=cover(meta);if(art)value.art=art}
    return {value,buttons,m};
  }
  function send(force=false,reply=null){
    if(hidden)return;
    const {value}=state();if(reply)value.reply=reply;
    const sig=JSON.stringify([value.title,value.artist,value.playing,value.canToggle,value.canPrevious,value.canNext,value.duration,value.art]);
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
    document.addEventListener(name,()=>send(),true);
  document.addEventListener("seeked",()=>{if(Date.now()-lastSent>500)send(true)},true);
  window.addEventListener("pageshow",()=>{hidden=false;send(true)});
  window.addEventListener("pagehide",()=>{
    hidden=true;cachedImage=null;cachedCover=null;cachedSrc="";lastMedia=null;
    if(timer){clearTimeout(timer);timer=null}
    window.dispatchEvent(new CustomEvent(E,{detail:JSON.stringify({type:"state",title:"",artist:"",playing:false,position:null,duration:null,canToggle:false})}));
  });
  window.addEventListener(C,async e=>{
    let request;try{request=JSON.parse(e.detail)}catch{return}
    if(hidden||!request||!Object.hasOwn(labels,request.action)||typeof request.id!=="string"||request.id.length>64)return;
    const {value,buttons,m}=state(),before=value.title+"\n"+value.artist;
    const action=request.action;
    let ok=false;
    try{
      if(value.title&&request.title===value.title&&request.artist===value.artist){
        if(buttons[action])buttons[action].click();
        else if(action==="toggle"&&m){if(m.paused)await m.play();else m.pause()}
        else return send(true,{id:request.id,ok:false});
        // A click alone is not an ACK. Confirm a state/metadata change, bounded
        // to this one command. Never retry a toggle or a skip.
        for(const ms of [0,80,160,320,500,700]){
          if(ms)await new Promise(r=>setTimeout(r,ms));
          if(hidden)return;
          const after=state().value;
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
