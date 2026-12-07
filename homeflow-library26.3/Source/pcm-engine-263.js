// Extend only a provisional tail fade for an exactly contiguous chunk.
// A real gap must keep the previous burst's fade and start a fresh attack.
// Keep PCM samples unchanged; avoid forcing a gap when the next chunk
// can still be scheduled contiguously. The initial lead remains 30 ms.
let v25PCM=null;
function v25PCMReset(){if(v25PCM){const bus=v25PCM;try{const g=bus.gain.gain,now=bus.ctx.currentTime;if(g.cancelAndHoldAtTime){g.cancelAndHoldAtTime(now);g.linearRampToValueAtTime(0,now+.005);setTimeout(()=>{try{bus.gain.disconnect()}catch{}},7);}else bus.gain.disconnect();}catch{}}v25PCM=null;}
const VL_PCM_FADE=.004, VL_PCM_ADJACENT=.000001;
function v25PCMEnvelope(bus,at,end){
 const g=bus.gain.gain,now=bus.ctx.currentTime;
 const adjacent=bus.start!==null&&Math.abs(at-bus.end)<=VL_PCM_ADJACENT;
 const extend=adjacent&&Number.isFinite(bus.tailStart)&&now<bus.tailStart;
 if(g.setValueAtTime){
  if(extend){
   // The prior attack may still be pending (including very short chunks).
   // Restore its peak at tailStart with a ramp, not an instantaneous step.
   g.cancelScheduledValues(bus.tailStart);
   g.linearRampToValueAtTime(1,bus.tailStart);
  }else{
   g.setValueAtTime(0,at);
   bus.attackEnd=at+Math.min(VL_PCM_FADE,(end-at)/2);
   g.linearRampToValueAtTime(1,bus.attackEnd);
   bus.start=at;
  }
  bus.tailStart=Math.max(extend?bus.tailStart:bus.attackEnd,end-Math.min(VL_PCM_FADE,(end-at)/2));
  g.setValueAtTime(1,bus.tailStart);g.linearRampToValueAtTime(0,end);
 }else if(!extend){bus.start=at;}
 bus.end=end;
}
function vlPlayCloudPCM(data,mime='audio/pcm;rate=24000'){
 if(!out||suppressAudio||!data)return;
 const raw=atob(data),n=Math.floor(raw.length/2),rate=Number(mime.match(/(?:^|;)\s*rate=(\d+)/i)?.[1])||24000;
 if(!n||![16000,22050,24000,44100,48000].includes(rate))return;
 if(!v25PCM||v25PCM.ctx!==out){v25PCMReset();const gain=out.createGain();gain.connect(out.destination);v25PCM={ctx:out,gain,end:0,start:null,last:0};}
 const bus=v25PCM,b=out.createBuffer(1,n,rate),a=b.getChannelData(0);
 for(let i=0;i<n;i++){let x=raw.charCodeAt(2*i)|(raw.charCodeAt(2*i+1)<<8);a[i]=(x>=32768?x-65536:x)/32768;}
 const now=out.currentTime;
 const contiguous=bus.end>0&&Math.abs(nextAt-bus.end)<=VL_PCM_ADJACENT&&nextAt>=now+.008;
 const at=contiguous?nextAt:Math.max(now+.030,nextAt),gap=bus.end>0&&at>bus.end+VL_PCM_ADJACENT;
 if(gap)vlTrace('pcm_gap','ms='+Math.round((at-bus.end)*1000));
 // Do not interpolate a normal waveform across packet boundaries.
 // A large sample derivative is not evidence of corrupted PCM.
 if(!gap&&bus.end>0&&Math.abs(a[0]-bus.last)>.15)vlTrace('pcm_edge','preserved');
 bus.last=a[n-1];const end=at+b.duration;v25PCMEnvelope(bus,at,end);nextAt=end;
 const s=out.createBufferSource();s.buffer=b;s.connect(bus.gain);playback.add(s);
 s.onended=()=>{playback.delete(s);try{s.disconnect()}catch{}if(!playback.size)touchWake();controls();};s.start(at);
 if(firstAt!==null){E.latency.textContent='Ответ: '+Math.round(performance.now()-firstAt+30)+' мс';firstAt=null;}controls();
}
