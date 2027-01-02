"use strict";
const HOST = "media.semenov.islandflow.chrome";
let port=null, ready=false, active=null, lastAttempt=0, retryMs=2000;
const states=new Map();
const allowed=["https://music.yandex.ru","https://music.yandex.com"];
const text=x=>typeof x==="string"?x.trim().slice(0,250):"";
const num=x=>typeof x==="number"&&Number.isFinite(x)&&x>=0?x:null;
const empty=()=>({type:"state",title:"",artist:"",playing:false,position:null,duration:null,canToggle:false});
const actions={toggle:"canToggle",seek:"canSeek",previous:"canPrevious",next:"canNext"};
const covers=new Map();
const pathClasses=new Set(["local-data","local-blob","unsupported-scheme","music-cdn","music-cdn-unrecognized","yandex-image-proxy","music-other","other-path","unparseable"]);
const artStatuses=new Set(["ready-page","metadata-cdn","player-cdn","local-unavailable","unsupported-source","no-current-cover","ready-cdn","cdn-unavailable","decode-failed","cover-too-large","frame-limit"]);
function safeCoverURL(value){
  if(typeof value!=="string"||value.length>1024)return null;
  try {
    const u=new URL(value);
    if(!["https:","http:"].includes(u.protocol)||!["avatars.yandex.net","avatars.mds.yandex.net","music-avatars.music.yandex.net"].includes(u.hostname)||u.username||u.password||u.port)return null;
    const p=u.pathname.match(/^\/get-music-content\/(\d{1,15})\/([A-Za-z0-9._-]{1,160})\/(?:m?\d{1,4}x\d{1,4}|orig|%{1,2}|%25(?:%25)?)(?:\/yandexMusic)?\/?$/);
    if(!p||p[2]==="."||p[2]==="..")return null;
    return "https://"+u.hostname+"/get-music-content/"+p[1]+"/"+p[2]+"/200x200";
  }catch{return null}
}
async function loadCover(url){
  const source=safeCoverURL(url);
  if(!source)return {art:null,status:"unsupported-source"};
  const other=source.includes("://avatars.yandex.net/")?source.replace("://avatars.yandex.net/","://avatars.mds.yandex.net/"):source.replace("://avatars.mds.yandex.net/","://avatars.yandex.net/");
  let failure="cdn-unavailable";
  for(const candidate of new Set([source,other])){
    const controller=new AbortController(),timeout=setTimeout(()=>controller.abort(),3000);
    let image;
    try{
      // Never follow redirects. An alternate, explicitly allowed CDN hostname
      // is tried independently, with the exact same public asset path.
      const response=await fetch(candidate,{credentials:"omit",referrerPolicy:"no-referrer",redirect:"error",signal:controller.signal});
      const type=response.headers.get("content-type")?.split(";")[0]?.trim().toLowerCase();
      if(!response.ok||!["image/jpeg","image/png","image/webp","image/avif"].includes(type))continue;
      const declared=Number(response.headers.get("content-length"));
      if(declared>1048576||!response.body){failure="cover-too-large";continue}
      const reader=response.body.getReader(), chunks=[];let total=0,oversized=false;
      for(;;){
        const {done,value}=await reader.read();if(done)break;
        total+=value.byteLength;if(total>1048576){await reader.cancel();oversized=true;break}
        chunks.push(value);
      }
      if(oversized){failure="cover-too-large";continue}
      try{image=await createImageBitmap(new Blob(chunks,{type}));}catch{failure="decode-failed";continue}
      if(!image.width||!image.height||image.width>4096||image.height>4096){failure="cover-too-large";continue}
      for(const size of [144,112,88,64]){
        const canvas=new OffscreenCanvas(size,size),side=Math.min(image.width,image.height);
        canvas.getContext("2d").drawImage(image,(image.width-side)/2,(image.height-side)/2,side,side,0,0,size,size);
        for(const quality of [.86,.69,.52,.36,.2,.13]){
          const jpeg=await canvas.convertToBlob({type:"image/jpeg",quality});
          const bytes=new Uint8Array(await jpeg.arrayBuffer());
          if(bytes.length>2098)continue;
          const b64=btoa(String.fromCharCode(...bytes));
          if(b64.length<=2800&&/^\/9j\/[A-Za-z0-9+/]+=*$/.test(b64))return {art:b64,status:"ready-cdn"};
        }
      }
      failure="cover-too-large";
    }catch{}finally{clearTimeout(timeout);image?.close()}
  }
  return {art:null,status:failure};
}
function requestCover(id,item){
  const u=item.value.artURL;if(!u||item.value.art)return;
  // Only current tab's cover. A removed tab, stale document or changed track
  // cannot supply artwork to another track, and URL never leaves Chrome.
  if(id!==active)return;
  let cached=covers.get(u);
  if(!cached){
    if(covers.size>=12)covers.delete(covers.keys().next().value);
    cached=loadCover(u);covers.set(u,cached);
    cached.then(result=>{if(!result.art){setTimeout(()=>{if(covers.get(u)===cached)covers.delete(u)},30000)}})
  }
  cached.then(result=>{
    const currentItem=states.get(id);
    if(!currentItem||active!==id||currentItem.session!==item.session||currentItem.value.artURL!==u)return;
    if((currentItem.value.art??null)===result.art&&currentItem.value.artStatus===result.status)return;
    if(result.art)currentItem.value.art=result.art;
    currentItem.value.artStatus=result.status;
    select(id,null,true);
  });
}
function sanitize(m){
  if(!m||m.type!=="state")return null;
  const v={type:"state",title:text(m.title),artist:text(m.artist),playing:m.playing===true,
    position:num(m.position),duration:num(m.duration),canToggle:m.canToggle===true,
    canSeek:m.canSeek===true&&num(m.duration)>0,canPrevious:m.canPrevious===true,canNext:m.canNext===true};
  if(typeof m.art==="string" && m.art.length<=2800 && /^\/9j\/[A-Za-z0-9+/]+=*$/.test(m.art)) v.art=m.art;
  const artURL=safeCoverURL(m.artURL);if(artURL)v.artURL=artURL;
  if(artStatuses.has(m.artStatus))v.artStatus=m.artStatus;
  if(typeof m.artOrigin==="string"&&/^[a-z0-9.-]{1,100}$/i.test(m.artOrigin))v.artOrigin=m.artOrigin.toLowerCase();
  if(pathClasses.has(m.artPathClass))v.artPathClass=m.artPathClass;
  if(m.reply&&typeof m.reply.id==="string"&&m.reply.id.length<=64&&typeof m.reply.ok==="boolean")
    v.reply={id:m.reply.id,ok:m.reply.ok};
  return v;
}
function current(){
  const item=states.get(active);
  if(!item)return empty();
  const {artURL,...value}=item.value;
  return {...value,session:item.session};
}
function route(connected,m){
  if(port!==connected)return;
  if(m?.type==="ready"){retryMs=2000;ready=true;return}
  if(!m || !Object.hasOwn(actions,m.action) || typeof m.id!=="string" || m.id.length>64)return;
  const item=states.get(active);
  const reject=()=>{if(port===connected)post({...current(),reply:{id:m.id,ok:false}})};
  if(!item || m.session!==item.session || !item.value[actions[m.action]] || Date.now()-item.time>15000){reject();return}
  if(m.action==="seek"&&(num(m.position)===null||m.position>=item.value.duration)){reject();return}
  // Pin to one top-level document. Reused tab IDs must never receive a late command.
  const target=item.doc?{documentId:item.doc}:{frameId:0};
  chrome.tabs.sendMessage(active,{action:m.action,id:m.id,position:m.action==="seek"?m.position:undefined,title:item.value.title,artist:item.value.artist},target).catch(reject);
}
function post(value){
  if(!port&&value.title&&Date.now()-lastAttempt>=retryMs){
    lastAttempt=Date.now();
    try{
      const connected=chrome.runtime.connectNative(HOST);port=connected;ready=false;
      connected.onDisconnect.addListener(()=>{
        void chrome.runtime.lastError;
        if(port===connected){port=null;ready=false;retryMs=Math.min(30000,retryMs*2)}
      });
      connected.onMessage.addListener(m=>route(connected,m));
    }catch{port=null;ready=false;retryMs=Math.min(30000,retryMs*2)}
  }
  if(!port)return;
  // Bound UTF-8 bytes, not JS characters. Never send a URL or fetch a cover.
  if(value.art&&new TextEncoder().encode(JSON.stringify(value)).length>4096){delete value.art;value.artStatus="frame-limit"}
  try{port.postMessage(value)}catch{port=null;ready=false;return}
  if(!value.title){const old=port;port=null;ready=false;retryMs=2000;lastAttempt=0;old.disconnect()}
}
function select(replyTab=null,reply=null,force=false){
  const now=Date.now();
  for(const [id,s] of states)if(now-s.time>15000)states.delete(id);
  const prior=states.get(active);
  const best=[...states.entries()].sort((a,b)=>Number(b[1].value.playing)-Number(a[1].value.playing)||b[1].changed-a[1].changed)[0];
  const previous=active;
  if(!prior||(!prior.value.playing&&best?.[1].value.playing))active=best?.[0]??null;
  if(!force&&previous===active&&replyTab!==active&&port)return;
  const value=current();
  if(reply&&active===replyTab)value.reply=reply;
  post(value);
  const item=states.get(active);if(item)requestCover(active,item);
}
chrome.runtime.onMessage.addListener((m,sender)=>{
  if(sender.id!==chrome.runtime.id||sender.frameId!==0||!sender.tab||!Number.isInteger(sender.tab.id))return;
  let url;try{url=new URL(sender.url)}catch{return}
  if(!allowed.includes(url.origin))return;
  if(sender.documentLifecycle && sender.documentLifecycle!=="active")return;
  const value=sanitize(m);if(!value)return;
  const reply=value.reply;delete value.reply;
  const id=sender.tab.id, doc=sender.documentId, old=states.get(id);
  const same=old && doc===old.doc && value.title===old.value.title && value.artist===old.value.artist;
  if(same&&value.artURL&&value.artURL===old.value.artURL&&!value.art){
    if(old.value.art)value.art=old.value.art;
    if(artStatuses.has(old.value.artStatus)&&!["metadata-cdn","player-cdn"].includes(old.value.artStatus))value.artStatus=old.value.artStatus;
  }
  if(value.title)states.set(id,{value,doc,time:Date.now(),session:same?old.session:crypto.randomUUID(),
    changed:same&&old.value.playing===value.playing?old.changed:Date.now()});
  else if(old?.doc===doc)states.delete(id);
  select(id,reply);
});
chrome.tabs.onRemoved.addListener(id=>{if(states.delete(id))select()});
chrome.tabs.onUpdated.addListener((id,change)=>{if((change.status==="loading"||change.discarded)&&states.delete(id))select()});
// A user can request one fresh reading while the normal reconnect is backed off.
// Chrome starts the host, never the other way round. No timer or extra permission.
chrome.action?.onClicked.addListener(tab=>{
  const item=states.get(tab.id);
  if(!item||port)return;
  lastAttempt=0;
  chrome.tabs.sendMessage(tab.id,{action:"refresh"},item.doc?{documentId:item.doc}:{frameId:0}).catch(()=>{});
});
