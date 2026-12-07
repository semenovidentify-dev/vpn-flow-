from pathlib import Path
from hashlib import sha256
h=Path(__file__).resolve().parent
raw=(h/'library26.html').read_bytes()
assert sha256(raw).hexdigest()=='154bf8711062dd7cfc1cab3237efdb2139a29b3e4675d71da03af1d0cac31fb8'
before,rest=raw.decode().split('<script>');s,after=rest.split('</script>')
def rep(a,b):
 global s
 assert s.count(a)==1,(a[:100],s.count(a));s=s.replace(a,b)
rep('function v25State(text)',(h/'model-health.js').read_text()+'\nfunction v25State(text)')
rep("v25Warming=v25Request('warm','',5000).then(r=>{v25Ready=r.ok===true;\n  v25State(v25Ready?'Локальная модель готова · e5-small':'Модель недоступна · работает механизм Library 23');\n  vlTrace('model_status',v25Ready?'ready cold_ms='+r.coldMs:'unavailable');\n }).finally(()=>{v25Warming=null;});return v25Warming;", """const generation=v261HealthGeneration,wasReady=v25Ready;
 const job=v25Request('warm','',5000).then(r=>{
  if(v25Mode!=='model'||generation!==v261HealthGeneration)return;
  if(!r?.ok&&['busy','rate'].includes(r?.reason))return;
  v25Ready=r?.ok===true&&r.version==='25.0.0'&&Number.isFinite(r.coldMs);
  v25State(v25Ready?'Локальная модель готова · e5-small':'Модель недоступна · работает резервный механизм');
  if(v25Ready!==wasReady||!wasReady)vlTrace('model_status',v25Ready?'ready cold_ms='+r.coldMs:'unavailable reason='+(r?.reason||'invalid_warm'));
 }).finally(()=>{if(v25Warming===job)v25Warming=null;});
 v25Warming=job;return job;""")
rep("const heartbeat=()=>{clearTimeout(v25Heartbeat);if(v25Mode==='model'&&(ready||wakeEnabled)){if(v25Ready)void v25Request('ping','',300);else void v25Warm();}v25Heartbeat=setTimeout(heartbeat,20000);};", "const heartbeat=()=>{clearTimeout(v25Heartbeat);if(v25Mode==='model'&&(ready||wakeEnabled)&&v261CanProbe())void v25Warm();v25Heartbeat=setTimeout(heartbeat,20000);};")
rep("vlInterruptTurn();stopAudio();v25Ready=false;if(v25Mode==='model')", "vlInterruptTurn();stopAudio();v261HealthGeneration++;v25Warming=null;v25Ready=false;if(v25Mode==='model')")
rep("const r=await v25Request('classify',text,150);\n  if(turn!==vlTurn", "const generation=v261HealthGeneration;\n  const r=(await v25Request('classify',text,150))||{ok:false,reason:'engine_unavailable'};\n  if(generation!==v261HealthGeneration||v25Mode!=='model')return null;\n  v261MarkUnavailable(r);\n  if(turn!==vlTurn")
# Avoid racing with an ongoing warm probe: leave the current request to cloud/legacy.
# Holding an explicit action is important for late tool results, especially open_app.
rep("(?:включ|выключ|заж|погас|запуст|останов|постав|переключ|следующ|предыдущ|сверни|закрой|запомни|сделай скриншот", "(?:открой|включ|выключ|заж|погас|запуст|останов|постав|переключ|следующ|предыдущ|сверни|закрой|запомни|сделай скриншот")
# Only start a classification for settled explicit task when it is needed;
# we deliberately leave the existing post-inference veto and action routing intact.
s=s.replace('Library 26','Library 26.1');before=before.replace('Library 26','Library 26.1')
ui=(before+'<script>'+s+'</script>'+after).encode();(h/'full.js').write_text(s);(h.parent/'Voice UI.html').write_bytes(ui);(h/'ui.sha256').write_text(sha256(ui).hexdigest()+'\n');print('L26.1',sha256(ui).hexdigest(),len(ui))
