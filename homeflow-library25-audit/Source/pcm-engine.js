// Streaming PCM envelope. A continuous stream keeps one gain bus; chunks are
// sample-aligned. Only burst edges/underruns ramp. Original WAVs are untouched.
let v25PCM=null;
function v25PCMReset(){if(v25PCM){const bus=v25PCM;try{const g=bus.gain.gain,now=bus.ctx.currentTime;if(g.cancelAndHoldAtTime){g.cancelAndHoldAtTime(now);g.linearRampToValueAtTime(0,now+.005);setTimeout(()=>{try{bus.gain.disconnect()}catch{}},7);}else bus.gain.disconnect();}catch{}}v25PCM=null;}
function v25PCMEnvelope(bus,at,end){
 const g=bus.gain.gain,now=out.currentTime,fade=.004;
 // AudioParam scheduling is mandatory in Chrome; the fallback only supports
 // legacy regression doubles that do not implement AudioParam.
 if(!g.setValueAtTime)return;
 const gap=at>bus.end+.002;
 let value=bus.end<=now?0:Math.min(1,Math.max(0,(bus.end-now)/fade));
 if(bus.start!==null&&now<bus.start+fade)value=Math.min(value,Math.max(0,(now-bus.start)/fade));
 g.cancelScheduledValues(now);g.setValueAtTime(value,now);
 if(gap||bus.start===null){g.setValueAtTime(0,at);g.linearRampToValueAtTime(1,at+Math.min(fade,(end-at)/2));bus.start=at;}
 else if(bus.start!==null&&now<bus.start+fade){g.setValueAtTime(0,Math.max(now,bus.start));g.linearRampToValueAtTime(1,bus.start+fade);}
 else if(value<1)g.linearRampToValueAtTime(1,Math.min(end,now+fade));
 g.setValueAtTime(1,Math.max(at, end-fade));g.linearRampToValueAtTime(0,end);
 bus.end=end;
}
function vlPlayCloudPCM(data,mime='audio/pcm;rate=24000'){
 if(!out||suppressAudio||!data)return;
 const raw=atob(data),n=Math.floor(raw.length/2),rate=Number(mime.match(/(?:^|;)\s*rate=(\d+)/i)?.[1])||24000;
 if(!n||![16000,22050,24000,44100,48000].includes(rate))return;
 if(!v25PCM||v25PCM.ctx!==out){v25PCMReset();const gain=out.createGain();gain.connect(out.destination);v25PCM={ctx:out,gain,end:0,start:null,last:0};}
 const bus=v25PCM,b=out.createBuffer(1,n,rate),a=b.getChannelData(0);
 for(let i=0;i<n;i++){let x=raw.charCodeAt(2*i)|(raw.charCodeAt(2*i+1)<<8);a[i]=(x>=32768?x-65536:x)/32768;}
 const at=Math.max(out.currentTime+.030,nextAt),gap=bus.end>0&&at>bus.end+.002;
 if(gap)vlTrace('pcm_gap','ms='+Math.round((at-bus.end)*1000));
 // Correct only an abrupt discontinuity at a contiguous chunk boundary.
 if(!gap&&bus.end>0&&Math.abs(a[0]-bus.last)>.15){const k=Math.min(n,Math.round(rate*.001));for(let i=0;i<k;i++){const t=i/k;a[i]=bus.last*(1-t)+a[i]*t;}vlTrace('pcm_edge','smoothed');}
 bus.last=a[n-1];const end=at+b.duration;v25PCMEnvelope(bus,at,end);nextAt=end;
 const s=out.createBufferSource();s.buffer=b;s.connect(bus.gain);playback.add(s);
 s.onended=()=>{playback.delete(s);try{s.disconnect()}catch{}if(!playback.size)touchWake();controls();};s.start(at);
 if(firstAt!==null){E.latency.textContent='Ответ: '+Math.round(performance.now()-firstAt+30)+' мс';firstAt=null;}controls();
}
