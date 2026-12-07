test('L26.1 verified warm, not mere transport ping, determines readiness',async()=>{
 const f=await localModelFixture();
 f.run("v25Request=async()=>({ok:true});v25Warm()");await f.advance();assert.equal(f.run('v25Ready'),false);
 f.run("v25Request=async()=>({ok:true,version:'25.0.0',coldMs:745});v25Warm()");await f.advance();assert.equal(f.run('v25Ready'),true);
 f.run("v25Request=async()=>({ok:false,reason:'engine_unavailable'});v25Warm()");await f.advance();assert.equal(f.run('v25Ready'),false);
});
test('L26.1 transient busy/rate does not invalidate a ready model',async()=>{
 for(const reason of ['busy','rate']){const f=await localModelFixture();f.run(`v25Request=async()=>({ok:false,reason:${JSON.stringify(reason)}});v25Warm()`);await f.advance();assert.equal(f.run('v25Ready'),true);}
});
test('L26.1 late warm result cannot re-enable legacy mode',async()=>{
 const f=await localModelFixture();f.run("v25Request=()=>new Promise(r=>setTimeout(()=>r({ok:true,version:'25.0.0',coldMs:745}),100));v25Warm();$('vlSemanticMode').value='legacy';$('vlSemanticMode').onchange()");await f.advance(120);
 assert.equal(f.run('v25Ready'),false);assert.equal(f.run('v25Active()'),false);assert.match(f.run("$('vlSemanticStatus').textContent"),/выключена/);
});
test('L26.1 old warm completion cannot overwrite a new mode generation',async()=>{
 const f=await localModelFixture();f.run("v25Request=()=>new Promise(r=>setTimeout(()=>r({ok:true,version:'25.0.0',coldMs:745}),100));v25Warm();$('vlSemanticMode').value='legacy';$('vlSemanticMode').onchange();v25Request=async()=>({ok:false,reason:'engine_unavailable'});$('vlSemanticMode').value='model';$('vlSemanticMode').onchange()");await f.advance(150);
 assert.equal(f.run('v25Ready'),false);assert.match(f.run("$('vlSemanticStatus').textContent"),/недоступна/);
});
test('L26.1 hard classifier failure falls back to cloud and marks model unavailable; later warm recovers',async()=>{
 const f=await localModelFixture();f.run("v25Request=async()=>({ok:false,reason:'worker_error'})");f.words('Я совсем вымотался');await f.advance(150);assert.equal(f.run('v25Ready'),false);f.audio();await f.advance(700);assert.equal(f.modes().length,1);f.end();
 f.run("v25Request=async()=>({ok:true,version:'25.0.0',coldMs:746});v25Warm()");await f.advance();assert.equal(f.run('v25Ready'),true);
});
test('L26.1 idle health probe never competes with current speech or pending tool',async()=>{
 const f=await localModelFixture();assert.equal(f.run('v261CanProbe()'),true);f.activity('START');assert.equal(f.run('v261CanProbe()'),false);f.activity('END');f.words('Я устал');assert.equal(f.run('v261CanProbe()'),false);f.run("vlTurn.ended=true;vlTurn.pending=1");assert.equal(f.run('v261CanProbe()'),false);
});
test('L26.1 open_app retains bounded preroll for later verified failure instead of premature cloud',async()=>{
 const f=await localModelFixture(null);f.run("vlItems.push({id:'fail261',event:'error_generic',text:'Не получилось.',blob:new Blob(['mock'])})");f.backend=async()=>({ok:false,error:'Это приложение ещё не добавлено'});f.words('Открой Freeform');f.audio();await f.advance(210);assert.deepEqual(f.modes(),[]);f.call('open261','open_app',{app:'Freeform'});f.end();await f.advance(700);assert.deepEqual(f.modes(),['local']);assert.equal(f.run('vlTurn.event'),'error_generic');assert.equal(f.requests.length,1);
});
test('L26.1 open_app without tool result still releases cloud on bounded deadline',async()=>{
 const f=await localModelFixture(null);f.words('Открой Freeform');f.audio();await f.advance(700);assert.deepEqual(f.modes(),['cloud']);assert.equal(f.requests.length,0);
});
