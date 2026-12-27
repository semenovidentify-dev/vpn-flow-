import {readFileSync} from "node:fs";
import {pathToFileURL} from "node:url";
import {resolve} from "node:path";
import assert from "node:assert/strict";
const {Windows}=await import(pathToFileURL(resolve(process.argv[2],"data.mjs")));
const {url,auth,local,ticket,staged}=JSON.parse(readFileSync(0,'utf8'));
for(const root of [url,local]) assert.equal(new URL(root).hostname,"127.0.0.1");
const a=new Windows((path,opts)=>fetch(url+path,opts));
const desktop=async (path,auth,body)=>{
  const reply=await fetch(local+'/api/'+path,{method:body?'POST':'GET',headers:{'Content-Type':'application/json',...(auth?{Authorization:'Bearer '+auth}:{})},body:body?JSON.stringify(body):undefined,redirect:'error'});
  assert.equal(reply.status,200);return reply.json();
};
const key=(await desktop('auth','',{value:ticket})).token;
const init=await a.start(auth);
assert.equal(init.running,true);
assert.equal(a.raw.total,125);assert.equal(a.raw.sources.length,2);
assert.equal((await a.change('run')).running,false);
assert.equal((await desktop('state',key)).running,false);
await desktop('run',key,{running:true});
assert.equal((await a.state()).running,true);
assert.equal((await a.change('source',1)).enabled[1],false);
assert.equal((await desktop('state',key)).sources[1].enabled,false);
assert.equal((await a.change('source',1)).enabled[1],true);
if(staged){
 let rows=[],before=0,counts=[];
 do{const p=await a.orders(before);counts.push(p.items.length);rows.push(...p.items);before=p.before;assert.ok(counts.length<=3)}while(before);
 assert.deepEqual(counts,[60,60,5]);assert.equal(new Set(rows.map(r=>r.id)).size,125);
 assert.ok(rows.every((r,i)=>i===0||rows[i-1].id>r.id));
 assert.ok(rows.every(r=>r.analysis.tags.includes('Логотип')&&r.analysis.budget===15000));
 const one=await a.orders(0,'sample007');assert.equal(one.items.length,1);assert.equal(one.items[0].analysis.contact.toLowerCase(),'sample007');
}else{
 await assert.rejects(a.orders(),/Сервер/);
}
console.log('OK: Windows JS ↔ two HTTP panels, '+(staged?'orders 60+60+5 and contact':'orders endpoint absent as expected'));
