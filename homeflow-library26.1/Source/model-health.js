// L26.1: verify actual model readiness, not just extension message transport.
// A health check may not steal an active turn or revive a disabled model.
let v261HealthGeneration=0;
function v261HardFailure(r){return !r||r.ok!==true&&['extension_unavailable','engine_unavailable','model_unavailable','worker_error','timeout'].includes(r.reason);}
function v261MarkUnavailable(r){
 if(v25Mode!=='model'||!v25Ready||!v261HardFailure(r))return;
 v25Ready=false;v25State('Модель недоступна · работает резервный механизм');
 vlTrace('model_status','unavailable reason='+(r?.reason||'unknown'));
}
function v261CanProbe(){return !v25Pending.size&&!v25Warming&&!vlServerSpeaking&&!vlInterimText&&!vlTurn.dialoguePending&&!vlTurn.pending&&(!vlTurn.requested&&!String(inputWords||vlWakeText).trim()||vlTurn.ended)&&!playback.size&&!vlLocalNode;}
