test('module03: confirmed dynamic app launch selects local response only for matching explicit request',async()=>{
 const f=await localModelFixture(null),args={app:'Freeform'},ok={ok:true,status:'launched',app:'Freeform',requested_app:'Freeform'};
 for(const q of ['Открой Freeform','Открой фриформ','Запусти приложение Freeform'])assert.equal(outcome262(f,'open_app',args,ok,q),'app_opened',q);
 for(const [r,q] of [[{...ok,status:'launch_accepted'},'Открой Freeform'],[{...ok,requested_app:'Safari'},'Открой Freeform'],[ok,'Открой Safari'],[ok,'Не открывай Freeform'],[ok,'Открой Freeform и включи музыку'],[ok,'Открой Freeform?']])assert.equal(outcome262(f,'open_app',args,r,q),null,q);
});
test('module03: four existing app clips are eligible; unknown clip is not automatically enabled',async()=>{
 const f=await fixture();for(const text of ['Открыла.','Уже на экране.','Можешь посмотреть.','Вот, открыла для тебя.'])assert.equal(f.run(`vlEligible(${JSON.stringify({event:'app_opened',text})})`),true,text);
 assert.equal(f.run("vlEligible({event:'app_opened',text:'Открыла любой файл.'})"),false);
});
test('module03: dynamic native launch, verified result, one local utterance',async()=>{
 const f=await localModelFixture(null);f.run("vlItems.push({id:'app03',event:'app_opened',text:'Открыла.',blob:new Blob(['mock'])})");f.backend=async()=>({ok:true,status:'launched',app:'Freeform',requested_app:'Freeform'});f.words('Открой фриформ');await f.advance(150);f.call('app03','open_app',{app:'Freeform'});f.end();await f.advance(700);assert.deepEqual(f.modes(),['local']);assert.equal(f.requests.length,1);
});
