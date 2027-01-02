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
  let sessionPosition=null,positionRefresh=null;
  function queuePositionRefresh(){
    if(hidden||positionRefresh!==null)return;
    positionRefresh=setTimeout(()=>{positionRefresh=null;send()},2000);
  }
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
          queuePositionRefresh();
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
  function activePlayerRoots(){
    // Exact class prefixes observed in the user-exported rendered player.
    // Prefer visible fullscreen so compact hidden controls cannot compete.
    const fullscreen=[...document.querySelectorAll('[role="dialog"][class*="FullscreenPlayerDesktop_root__"]')].filter(visibleElement);
    if(fullscreen.length)return fullscreen;
    return [...document.querySelectorAll('section[class*="PlayerBarDesktopWithBackgroundProgressBar_root__"],[data-test-id="PLAYERBAR_DESKTOP"],[data-test-id="VIBE_PLAYERBAR"],[data-test-id="PLAYERBAR"],[aria-label="Плеер"],[aria-label="Player"],[class*="PlayerBarDesktop_root__"]')].filter(visibleElement);
  }
  function controls(){
    const roots=activePlayerRoots();
    // Official accessibility guide identifies a player landmark, including
    // accessible names provided via aria-labelledby rather than aria-label.
    for(const root of roots.length?[]:document.querySelectorAll('section[aria-labelledby],[role="region"][aria-labelledby]')){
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

  // Match a public Yandex album-cover asset, not a search, playlist, arbitrary
  // image or account endpoint. Canonicalize resolution (including mNNNxNNN)
  // and strip optional query/fragment so no tracking parameters leave the page.
  function coverURL(source,depth=0){
    if(typeof source!=="string"||source.length>2048||depth>1)return null;
    try{
      const normalized=/^(avatars\.yandex\.net|avatars\.mds\.yandex\.net|music-avatars\.music\.yandex\.net)\//i.test(source)?"https://"+source:source;
      const u=new URL(normalized,location.href);
      if(u.username||u.password||u.port)return null;
      // The exact Next.js image proxy can embed a public artwork URL. Parse
      // only that one field locally, never request the proxy or its query.
      if(depth===0 && u.protocol==="https:"&&["music.yandex.ru","music.yandex.com"].includes(u.hostname)&&u.pathname==="/_next/image"){
        return coverURL(u.searchParams.get("url"),1);
      }
      if(!["https:","http:"].includes(u.protocol)||!["avatars.yandex.net","avatars.mds.yandex.net","music-avatars.music.yandex.net"].includes(u.hostname))return null;
      const p=u.pathname.match(/^\/get-music-content\/(\d{1,15})\/([A-Za-z0-9._-]{1,160})\/(?:m?\d{1,4}x\d{1,4}|orig|%{1,2}|%25(?:%25)?)(?:\/yandexMusic)?\/?$/);
      if(!p||p[2]==="."||p[2]==="..")return null;
      // Historical HTTP references are UPGRADED; requests are HTTPS only.
      return "https://"+u.hostname+"/get-music-content/"+p[1]+"/"+p[2]+"/200x200";
    }catch{return null}
  }
  function coverProbe(source){
    if(typeof source!=="string")return {};
    if(source.startsWith("data:"))return {artPathClass:"local-data"};
    try{
      const u=new URL(/^(avatars\.yandex\.net|avatars\.mds\.yandex\.net|music-avatars\.music\.yandex\.net)\//i.test(source)?"https://"+source:source,location.href);
      if(u.protocol==="blob:")return {artPathClass:"local-blob"};
      if(!["http:","https:"].includes(u.protocol))return {artPathClass:"unsupported-scheme"};
      const host=/^[a-z0-9.-]{1,100}$/i.test(u.hostname)?u.hostname.toLowerCase():undefined;
      const p=u.pathname;
      const kind=p.startsWith("/get-music-content/")?(coverURL(source)?"music-cdn":"music-cdn-unrecognized"):
        p==="/_next/image"?"yandex-image-proxy":p.startsWith("/get-music/")?"music-other":"other-path";
      return {artOrigin:host,artPathClass:kind};
    }catch{return {artPathClass:"unparseable"}}
  }
  const coverKey=u=>coverURL(u)?.replace(/^https:\/\/[^/]+/,"")??null;
  const normalizedText=x=>clean(x).normalize("NFKC").toLowerCase().replace(/\s+/g," ");
  function visibleElement(el){
    return !!el&&el.getClientRects().length>0&&!el.closest('[hidden],[aria-hidden="true"],[inert]')&&
      (typeof el.checkVisibility!=="function"||el.checkVisibility({checkOpacity:true,checkVisibilityCSS:true}));
  }
  // Current player ONLY, and only if its visible identity matches the Media
  // Session title + artist. Never take the first image on the page/playlist.
  function playerCover(title,artist){
    if(!title||!artist)return null;
    const roots=activePlayerRoots();
    const wantedTitle=normalizedText(title),wantedArtist=normalizedText(artist);
    const matches=[];
    for(const root of roots){
      const coverElements=[...root.querySelectorAll('[class*="PlayerBarDesktopWithBackgroundProgressBar_cover"] img,[class*="PlayerBarDesktop_cover"] img,[data-test-id="PLAYERBAR_COVER"] img,[data-test-id="TRACK_COVER"] img,img[data-test-id="TRACK_COVER"],img[data-test-id="PLAYERBAR_COVER"],img[class*="PlayerBarDesktopWithBackgroundProgressBar_cover__"],img[class*="FullscreenPlayerDesktopPoster_cover__"],[class*="PlayerBarDesktopWithBackgroundProgressBar_cover"] > picture img')].filter(visibleElement);
      if(!coverElements.length)continue;
      const titleElements=[...root.querySelectorAll('[data-test-id="TRACK_TITLE"],[data-test-id="PLAYERBAR_TRACK_TITLE"],[data-test-id="TRACK_NAME"],[class*="Meta_title__"],[class*="FullscreenPlayerDesktopContent_title__"],[class*="PlayerBarDesktopWithBackgroundProgressBar_title"],a[href*="/track/"]')].filter(visibleElement);
      const artistElements=[...root.querySelectorAll('[data-test-id="ARTIST_NAME"],[data-test-id="PLAYERBAR_ARTIST"],[class*="Meta_artists__"],[class*="Meta_artist__"],[class*="FullscreenPlayerDesktopContent_artists__"],[class*="PlayerBarDesktopWithBackgroundProgressBar_artist"],a[href*="/artist/"]')].filter(visibleElement);
      const values=els=>els.flatMap(el=>[normalizedText(el.textContent),normalizedText(el.getAttribute("aria-label"))]).filter(Boolean);
      if(!values(titleElements).includes(wantedTitle))continue;
      const artists=values(artistElements),parts=wantedArtist.split(/\s*[,;·]\s*/).filter(Boolean);
      if(!artists.includes(wantedArtist)&&(!parts.length||!parts.every(p=>artists.includes(p))))continue;
      const images=[...new Set(coverElements)].map(img=>({img,source:img.currentSrc||img.src,url:coverURL(img.currentSrc||img.src)})).filter(x=>x.source);
      const allowed=images.filter(x=>x.url);
      const keys=new Set(allowed.map(x=>coverKey(x.url)));
      if(keys.size===1&&allowed.length)matches.push(allowed[0]);
      // An already-decoded, origin-clean image from the exact current player
      // can be encoded locally even if its address is not a requestable CDN.
      // No new request is made for such a source.
      else if(!allowed.length&&images.length===1&&images[0].img.complete&&images[0].img.naturalWidth)matches.push(images[0]);
    }
    const keys=new Set(matches.map(x=>x.url?coverKey(x.url):x.source));
    return keys.size===1&&matches.length?matches[0]:null;
  }
  let cachedImage=null,cachedSrc="",cachedCover=null;
  function encodeImage(image){
    if(!image?.complete||!image.naturalWidth||!image.naturalHeight||image.naturalWidth>4096||image.naturalHeight>4096)return null;
    try{
      for(const size of [112,88,64]){
        const c=document.createElement("canvas");c.width=c.height=size;
        const side=Math.min(image.naturalWidth,image.naturalHeight);
        c.getContext("2d").drawImage(image,(image.naturalWidth-side)/2,(image.naturalHeight-side)/2,side,side,0,0,size,size);
        for(const q of [.72,.47,.29,.16]){
          const b=c.toDataURL("image/jpeg",q).split(",")[1];
          if(b&&b.length<=2800&&/^\/9j\//.test(b))return b;
        }
      }
    }catch{}
    return null;
  }
  let localImage=null;
  function safeLocalURL(source){
    if(typeof source!=="string")return null;
    if(source.length<=1398200&&/^data:image\/(?:jpeg|png|webp|avif);base64,[A-Za-z0-9+/]+=*$/i.test(source))return source;
    try{
      const u=new URL(source);
      if(u.protocol==="blob:"&&u.origin===location.origin&&u.href.length<=512&&!u.search&&!u.hash)return u.href;
    }catch{}
    return null;
  }
  function localArtwork(url,title,artist){
    if(localImage?.url===url&&localImage.title===title&&localImage.artist===artist)return localImage.art;
    const item={url,title,artist,art:null};
    localImage=item;
    const image=new Image();
    image.onload=()=>{
      if(localImage!==item||hidden)return;
      const meta=navigator.mediaSession?.metadata;
      if(clean(meta?.title)!==title||clean(meta?.artist)!==artist||
         !meta?.artwork?.some(a=>safeLocalURL(a.src)===url))return;
      item.art=encodeImage(image);artworkSnapshot=null;send(true);
    };
    image.onerror=()=>{};
    // Only the exact data/blob supplied in the current MediaMetadata. A blob
    // must belong to this Yandex page; no fetch to any website.
    image.src=url;
    return item.art;
  }
  // Same-origin metadata may refer to an image the current document has
  // already decoded. Exact CSS lookup only; no scanning galleries or fetching
  // an unapproved address. The resolved currentSrc must match the metadata.
  function exactDecodedImage(srcs){
    if(typeof CSS==="undefined"||typeof CSS.escape!=="function")return null;
    for(const src of srcs){
      try {
        if(typeof src!=="string"||src.length>1024)continue;
        const u=new URL(src,location.href);
        if(u.origin!==location.origin||u.protocol!=="https:"||u.username||u.password||u.port)continue;
        const values=[u.href,u.pathname+u.search+u.hash];
        const img=document.querySelector(values.map(v=>`img[src="${CSS.escape(v)}"]`).join(","));
        if(img?.complete&&img.naturalWidth&&(img.currentSrc||img.src)===u.href)return img;
      }catch{}
    }
    return null;
  }
  let artworkSnapshot=null;
  function artwork(meta,title,artist){
    const srcs=meta?.artwork?.slice(0,8).map(a=>a.src).filter(s=>typeof s==="string")??[];
    const signature=JSON.stringify([title,artist,srcs]);
    if(artworkSnapshot&&artworkSnapshot.signature===signature&&Date.now()-artworkSnapshot.at<5000)return artworkSnapshot.value;
    const save=value=>{artworkSnapshot={signature,at:Date.now(),value};return value};
    const targets=srcs.map(coverURL).filter(Boolean);
    const target=targets[0]??null;
    const asset=coverKey(target);
    const local=srcs.map(safeLocalURL).find(Boolean);
    const dom=target?null:playerCover(title,artist);
    // MediaMetadata is preferred. A DOM image can match the same asset at a
    // different resolution; only a verified current-player identity is used
    // as fallback if metadata lacks a usable URL.
    const expected=target??dom?.url;
    const probe=coverProbe(srcs[0]??dom?.source);
    let image=target?null:exactDecodedImage(srcs);
    if(!image&&dom&&(!asset||coverKey(dom.url)===asset))image=dom.img;
    if(image){
      const src=image.currentSrc||image.src;
      if(cachedImage!==image||cachedSrc!==src){cachedImage=image;cachedSrc=src;cachedCover=encodeImage(image)}
      if(cachedCover)return save({...probe,art:cachedCover,artStatus:"ready-page"});
    }
    if(local){
      const art=localArtwork(local,title,artist);
      if(art)return save({...probe,art,artStatus:"ready-page"});
    } else {localImage=null}
    if(expected)return save({...probe,artURL:expected,artStatus:target?"metadata-cdn":"player-cdn"});
    return save({...probe,artStatus:local?"local-unavailable":(srcs.length||dom?.source)?"unsupported-source":"no-current-cover"});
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
    if(has)Object.assign(value,artwork(meta,title,artist))
    return {value,buttons,m};
  }
  function send(force=false,reply=null){
    if(hidden)return;
    const {value}=state();if(reply)value.reply=reply;
    const sig=JSON.stringify([value.title,value.artist,value.playing,value.canToggle,value.canSeek,value.canPrevious,value.canNext,value.duration,value.art,value.artURL,value.artStatus,value.artOrigin,value.artPathClass]);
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
    hidden=true;if(positionRefresh!==null){clearTimeout(positionRefresh);positionRefresh=null}finished=null;cachedImage=null;cachedCover=null;cachedSrc="";artworkSnapshot=null;lastMedia=null;sessionPosition=null;localImage=null;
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
        }else {
          const key=action==="toggle"?(value.playing?"pause":"play"):action==="previous"?"previoustrack":"nexttrack";
          const handler=handlers.get(key);
          if(handler)await handler({action:key});
          else if(buttons[action])buttons[action].click();
          else if(action==="toggle"&&m){if(m.paused)await m.play();else m.pause()}
          else return send(true,{id:request.id,ok:false});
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
