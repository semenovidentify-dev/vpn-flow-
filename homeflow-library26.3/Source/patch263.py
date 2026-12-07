from pathlib import Path
from hashlib import sha256
h=Path(__file__).resolve().parent
raw=(h/'library262.html').read_bytes()
assert sha256(raw).hexdigest()=='7e1deb31a56aede4623cb077626e1e86d23a8ad6f523f99fba6528d28a641737'
before,rest=raw.decode().split('<script>');s,after=rest.split('</script>')
def rep(a,b):
 global s
 assert s.count(a)==1,(a[:120],s.count(a));s=s.replace(a,b)
rep((h/'pcm-engine-l262.js').read_text().strip(),(h/'pcm-engine-263.js').read_text().strip())
rep("if(v25Active()){if(vlInputReady())void v25Classify(vlTurn);else v25Schedule();return;}","""if(v25Active()){
  // PCM can arrive after the classifier has already abstained. The cached
  // promise does not run its finally twice. Do not wait another 650 ms.
  const text=String(inputWords||vlWakeText).trim();
  if(vlInputReady()&&vlTurn.semanticText===text&&vlTurn.semanticResult&&!vlTurn.dialoguePending&&!vlTurn.pending&&!vlPossibleAction(text)){
   vlFlushCloud('semantic_settled_fallback');return;
  }
  if(vlInputReady())void v25Classify(vlTurn);else v25Schedule();return;
 }""")
rep("const generation=v261HealthGeneration;\n  const r=(await v25Request('classify',text,150))", """// The assistant's exact standalone name is an activation, not a semantic
  // class. Keep all compound/longer speech on the normal classifier path.
  if(vlBareName(text)&&!turn.callIds.size){
   const played=await vlTryRoute(()=>turn===vlTurn&&vlBareName(inputWords||vlWakeText)&&!turn.callIds.size?'wake':null,turn.id,'direct_wake');
   if(played)return 'wake';
   if(turn!==vlTurn||turn.ended||turn.phase!=='collecting')return null;
  }
  const generation=v261HealthGeneration;
  const r=(await v25Request('classify',text,150))""")
rep("perfTool(fc.name,vlNow()-began);", """perfTool(fc.name,vlNow()-began);
 // Privacy-safe diagnostics: never emit dictated text, title or raw errors.
 if(fc.name==='apple_note'){
  const status=result?.ok===true?(result.status==='created'?'created':'unconfirmed'):'failed';
  const reason=status==='failed'?(/permission|not authorized|not permitted|denied|разрешен|доступ|-1743/iu.test(String(result?.error||''))?'permission': 'backend_failure'):
    status==='created'?(vl262Outcome('apple_note',effectiveArgs,result,vlSingle(inputWords||vlWakeText),inputWords||vlWakeText)==='note_saved'?'eligible':'route_mismatch'):'unconfirmed';
  vlTrace('note_result','status='+status+' reason='+reason);
 }""")
s=s.replace('Library 26.2','Library 26.3');before=before.replace('Library 26.2','Library 26.3')
ui=(before+'<script>'+s+'</script>'+after).encode();(h/'full.js').write_text(s);(h.parent/'Voice UI.html').write_bytes(ui);(h/'ui.sha256').write_text(sha256(ui).hexdigest()+'\n');print('L26.3',sha256(ui).hexdigest(),len(ui))
