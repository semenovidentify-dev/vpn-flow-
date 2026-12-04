package media.musicflow.remote;

/** Android-only presentation guards for the paired Mac web interface. No new playback commands. */
final class NativePlayerScript {
    private NativePlayerScript(){}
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
 if(typeof artwork!=='function'||typeof ambientArtwork!=='function')return;
 const baseArtwork=artwork,baseAmbient=ambientArtwork;
 // Keep the last decoded artwork visible while the next cover is prepared. Reuse an
 // already running neighbor request for at most 80ms; never increase concurrency.
 let wanted='',sequence=0;
 artwork=function(src){
  src=typeof src==='string'?src:'';
  if(!src&&resuming()&&artObject&&displayedArtKey)return;
  if(src===wanted&&(src===artKey||prefetchJobs.has(src))){maybeFinishCover();return;}
  wanted=src;const rev=++sequence;
  const run=()=>{if(rev!==sequence)return;const old=artObject,job=baseArtwork(src);if(src&&old&&artObject===old&&displayedArtKey){$('cover').hidden=false;Promise.resolve(job).then(()=>{if(wanted===src&&artKey===src&&displayedArtKey!==src&&!coverHandoff)$('cover').hidden=true;});}return job;};
  if(src&&src!==artKey&&prefetchJobs.has(src))return Promise.race([prefetchJobs.get(src),new Promise(resolve=>setTimeout(resolve,80))]).then(run,run);
  return run();
 };
 // Rasterize once, then swap only after the new low-resolution bitmap is decoded.
 // Do not revoke the previous URL until the replacement is visible.
 let ambientRevision=0;
 ambientArtwork=function(img,fallback){
  const rev=++ambientRevision,cover=artObject;
  try{
   const canvas=document.createElement('canvas');canvas.width=canvas.height=64;
   const ctx=canvas.getContext('2d');if(!ctx||!('filter' in ctx)){if(!ambientObject)baseAmbient(img,fallback);return;}
   ctx.filter='blur(3px) saturate(1.62)';ctx.drawImage(img,-10,-10,84,84);
   const data=canvas.toDataURL('image/png');
   const bytes=Uint8Array.from(atob(data.slice(data.indexOf(',')+1)),x=>x.charCodeAt(0));
   const blob=new Blob([bytes],{type:'image/png'});
   (async()=>{
    if(rev!==ambientRevision||cover!==artObject||!cover)return;
    if(!blob){if(!ambientObject)baseAmbient(img,fallback);return;}
    const url=URL.createObjectURL(blob),probe=new Image();probe.src=url;
    try{await probe.decode();}catch{URL.revokeObjectURL(url);return;}
    if(rev!==ambientRevision||cover!==artObject){URL.revokeObjectURL(url);return;}
    const el=$('ambient-cover'),old=ambientObject;
    ambientObject=url;el.classList.add('preblurred');el.src=url;el.hidden=false;
    if(old)URL.revokeObjectURL(old);
   })();
  }catch{if(!ambientObject)baseAmbient(img,fallback);}
 };
})();
""";
}
