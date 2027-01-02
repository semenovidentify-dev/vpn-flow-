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
function safeCoverURL(value){
  if(typeof value!=="string"||value.length>1024)return null;
  try {
    const u=new URL(value);
    return u.protocol==="https:"&&["avatars.yandex.net","avatars.mds.yandex.net"].includes(u.hostname)&&
      !u.username&&!u.password&&!u.port&&!u.search&&!u.hash&&u.pathname.startsWith("/get-music-content/")?u.href:null;
  }catch{return null}
}
async function loadCover(url){
  if(!safeCoverURL(url))return null;
  const controller=new AbortController(),timeout=setTimeout(()=>controller.abort(),3500);
  let image;
  try{
    const response=await fetch(url,{credentials:"omit",referrerPolicy:"no-referrer",redirect:"error",signal:controller.signal});
    if(!response.ok||!["image/jpeg","image/png","image/webp"].includes(response.headers.get("content-type")?.split(";")[0]))return null;
    const declared=Number(response.headers.get("content-length"));if(declared>1048576||!response.body)return null;
    const reader=response.body.getReader(), chunks=[];let total=0;
    for(;;){
      const {done,value}=await reader.read();if(done)break;
      total+=value.byteLength;if(total>1048576){await reader.cancel();return null}
      chunks.push(value);
    }
    image=await createImageBitmap(new Blob(chunks,{type:response.headers.get("content-type")?.split(";")[0]}));
    if(!image.width||!image.height||image.width>4096||image.height>4096)return null;
    const canvas=new OffscreenCanvas(112,112),side=Math.min(image.width,image.height);
    canvas.getContext("2d").drawImage(image,(image.width-side)/2,(image.height-side)/2,side,side,0,0,112,112);
    for(const quality of [.86,.69,.52,.36,.2]){
      const jpeg=await canvas.convertToBlob({type:"image/jpeg",quality});
      const bytes=new Uint8Array(await jpeg.arrayBuffer());
      if(bytes.length>2098)continue;
      const b64=btoa(String.fromCharCode(...bytes));
      if(b64.length<=2800&&/^\/9j\/[A-Za-z0-9+/]+=*$/.test(b64))return b64;
    }
  }catch{}finally{clearTimeout(timeout);image?.close()}
  return null;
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
    cached.then(art=>{if(!art){setTimeout(()=>{if(covers.get(u)===cached)covers.delete(u)},30000)}})
  }
  cached.then(art=>{
    const currentItem=states.get(id);
    if(!art||!currentItem||active!==id||currentItem.session!==item.session||currentItem.value.artURL!==u)return;
    if(currentItem.value.art===art)return;
    currentItem.value.art=art;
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
  if(value.art&&new TextEncoder().encode(JSON.stringify(value)).length>4096)delete value.art;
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
  if(same&&value.artURL&&value.artURL===old.value.artURL&&!value.art&&old.value.art)value.art=old.value.art;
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
