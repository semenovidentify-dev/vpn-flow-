function timer262(n=5){return {ok:true,alarm:{id:'0123456789abcdef01234567',label:'Таймер',status:'scheduled',at:new Date(Date.now()+n*60000).toISOString()}};}
function outcome262(f,name,args,r,q){return f.run(`vlOutcome(${JSON.stringify(name)},${JSON.stringify(args)},${JSON.stringify(r)},${JSON.stringify(q)})`);}
test('L26.2 timer confirms matching numeric and spoken duration only after persistence',async()=>{
 const f=await localModelFixture(null),r=timer262();
 for(const q of ['Поставь таймер на 5 минут','Соня, запусти таймер на пять минут','Установи таймер на пять минут'])assert.equal(outcome262(f,'alarm',{action:'timer',minutes:'5'},r,q),'timer_started',q);
});
test('L26.2 timer refuses wrong duration, status, target and malformed backend',async()=>{
 const f=await localModelFixture(null),r=timer262(),a={action:'timer',minutes:'5'},q='Поставь таймер на пять минут';
 for(const [args,res,spoken] of [[{...a,minutes:'10'},r,q],[a,timer262(10),q],[a,{...r,ok:false},q],[a,{ok:true},q],[a,{...r,alarm:{...r.alarm,status:'cancelled'}},q],[a,{...r,alarm:{...r.alarm,id:'bad'}},q],[a,{...r,alarm:{...r.alarm,at:'bad'}},q],[{...a,scenario:'чай'},r,q],[{...a,label:'чай'},r,q],[{...a,action:'set'},r,q],[a,r,'Не поставь таймер на пять минут'],[a,r,q+' и открой Chrome'],[a,r,q+'?']]) assert.equal(outcome262(f,'alarm',args,res,spoken),null,spoken);
});
test('L26.2 only exact verified plain note gets local confirmation',async()=>{
 const f=await localModelFixture(null),a={title:'Покупки',text:'купить чай'},r={ok:true,status:'created',title:'Покупки'};
 assert.equal(outcome262(f,'apple_note',a,r,'Создай заметку с текстом купить чай'),'note_saved');
 for(const [args,res,q] of [[{...a,text:'купить кофе'},r,'Создай заметку с текстом купить чай'],[a,{...r,title:'Другое'},'Создай заметку с текстом купить чай'],[a,{...r,status:'accepted'},'Создай заметку с текстом купить чай'],[a,{...r,ok:false},'Создай заметку с текстом купить чай'],[a,r,'Не создай заметку с текстом купить чай'],[a,r,'Создай заметку с текстом купить чай?'],[a,r,'Создай заметку с текстом купить чай и включи свет'],[a,r,'Создай заметку с текстом купить, чай']])assert.equal(outcome262(f,'apple_note',args,res,q),null,q);
});
test('L26.2 activate only safe existing timer and note recordings',async()=>{
 const f=await localModelFixture(null);
 for(const [event,text,ok] of [['timer_started','Таймер запустила.',true],['timer_started','Время пошло.',true],['timer_started','Напомню, когда время выйдет.',false],['timer_finished','Таймер закончился.',false],['note_saved','Сохранила заметку.',true],['note_saved','Добавила, ничего не потеряется.',false],['clipboard_copied','Скопировала.',false]])assert.equal(f.run(`vlEligible(${JSON.stringify({event,text})})`),ok,text);
});
test('L26.2 timer route integrated with actual tool path and suppresses repeat PCM',async()=>{
 const f=await localModelFixture(null);f.run("vlItems.push({id:'timer262',event:'timer_started',text:'Таймер запустила.',blob:new Blob(['mock'])})");f.backend=async()=>timer262();f.words('Поставь таймер на пять минут');f.audio();await f.advance(210);f.call('timer262','alarm',{action:'timer',minutes:'5'});f.end();await f.advance(700);assert.deepEqual(f.modes(),['local']);assert.equal(f.run('vlTurn.event'),'timer_started');assert.equal(f.requests.length,1);
});
test('L26.2 note route integrated and no premature cloud release',async()=>{
 const f=await localModelFixture(null);f.run("vlItems.push({id:'note262',event:'note_saved',text:'Сохранила заметку.',blob:new Blob(['mock'])})");f.backend=async()=>({ok:true,status:'created',title:'Покупки'});f.words('Создай заметку с текстом купить чай');f.audio();await f.advance(210);assert.deepEqual(f.modes(),[]);f.call('note262','apple_note',{title:'Покупки',text:'купить чай'});f.end();await f.advance(700);assert.deepEqual(f.modes(),['local']);assert.equal(f.run('vlTurn.event'),'note_saved');assert.equal(f.requests.length,1);
});
test('L26.2 wrong social prediction cannot swallow create or set command',async()=>{
 for(const q of ['Создай заметку с текстом купить чай','Установи таймер на пять минут']){const f=await localModelFixture('rest');f.words(q);await f.advance(150);assert.deepEqual(f.modes(),[]);f.audio();await f.advance(700);assert.deepEqual(f.modes(),['cloud']);}
});
