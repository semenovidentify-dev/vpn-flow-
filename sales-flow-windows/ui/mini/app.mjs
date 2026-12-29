import {flow} from './flow.mjs';
import {Windows,decode,states,title,periods} from './data.mjs';
import {esc,ico,btn,money,age,art,dt,plural,spark,glass} from './ui.mjs';

import {contacts,username,byName} from './contacts.mjs';
import {appear,sheets} from './motion.mjs';

const $=id=>document.getElementById(id);
const sheet=$('sheet'),tg=window.Telegram?.WebApp;
const provider=new Windows();
let s=null,dash=null,names=[],page='home',period=0,mode='all',dateLimit=null,query='',logFilter='all',logPeriod=null;
let detailItem=null,dashSerial=0,sessionEnded=false,syncNeeded=false,editEpoch=0;
let look='auto',pending=false,toastTimer,loadError='',refreshing=false;
try{look=localStorage.getItem('sf-tone')||look}catch{}
const platform=matchMedia('(prefers-color-scheme:dark)');
const supports=v=>{try{return !!tg?.isVersionAtLeast(v)}catch{return false}};
const layers=sheets(sheet,tg,supports,backButton);
const handleFlow=flow(provider,modal,layers,sync,endSession);
const find=id=>[...s.events,...dash.recent].find(e=>e.id===Number(id));
const active=()=>s.enabled.filter(Boolean).length;
const srcText=()=>plural(active(),['источник','источника','источников']);
const words={home:'Главная',feed:'Заявки',sources:'Источники',settings:'Настройки',log:'Журнал'};
const navData=[['home','home'],['feed','inbox'],['sources','radio'],['settings','settings']];
let logParent='home',returnStats=false;
const scrollPositions=new Map();
const label=t=>'aria-label="'+esc(t)+'"';
const line=(name,value)=>'<div class="line"><span>'+esc(name)+'</span><b>'+esc(value)+'</b></div>';
const seg=(act,obj,current)=>'<div class="seg">'+Object.entries(obj).map(([id,t])=>btn(act,t,'',id,'aria-pressed="'+(current===id)+'"')).join('')+'</div>';
function note(t){clearTimeout(toastTimer);$('toast').textContent=t;$('toast').hidden=false;toastTimer=setTimeout(()=>$('toast').hidden=true,2800)}
function haptic(){if(supports('6.1'))try{tg.HapticFeedback.selectionChanged()}catch{}}
function theme(){
  const tone=look==='auto'?(tg?.colorScheme||(platform.matches?'dark':'light')):look;
  document.documentElement.dataset.tone=tone;
  const color=tone==='dark'?'#171717':'#fcfcfc';
  document.querySelector('meta[name=theme-color]').content=color;
  if(supports('6.9'))try{tg.setHeaderColor(color);tg.setBackgroundColor(color)}catch{}
  if(supports('7.10'))try{tg.setBottomBarColor(color)}catch{}
}
function backButton(){
  if(!supports('6.1'))return;
  if(sheet.open||page!=='home')tg.BackButton.show();else tg.BackButton.hide();
}
const round=(act,ic,name,id='')=>btn(act,ico(ic),'round glass',id,label(name)+' title="'+esc(name)+'"');
const picker=value=>btn('period',periods[value]+ico('down'),'picker');
const heading=(name,action='')=>'<div class="heading"><h2>'+esc(name)+'</h2>'+action+'</div>';
function header(){
  const home=page==='home';
  const left=home?round('journal','history','Журнал проверок'):round('back','back','Назад');
  const right=home?round('search','search','Найти заявку'):
    page==='feed'?picker(dateLimit??3):page==='log'?picker(logPeriod??3):'';
  $('head').innerHTML=left+'<h1>'+esc(home?'Sales Flow':words[page])+'</h1><div class="right">'+right+'</div>';
}
function dock(){
  const selected=page==='log'?logParent:page;
  const node=$('dock');
  if(!node.children.length){
    node.innerHTML='<nav aria-label="Разделы" data-lens="dock" class="glass"><span class="selection"></span>'+
    navData.map(([id,ic])=>btn('page',ico(ic),'nav',id,label(words[id])+' title="'+words[id]+'"')).join('')+'</nav>';
  }
  const i=navData.findIndex(a=>a[0]===selected);
  node.querySelector('nav').dataset.tab=String(i);
  node.querySelectorAll('.nav').forEach((el,j)=>el.setAttribute('aria-current',j===i?'page':'false'));
  backButton();
}
function hero(){
  const run=s.running,ok=active()>0;
  const stateText=provider.raw.label,reconnect=run&&!provider.raw.online;
  const can=provider.raw.ready||run;
  const desc=provider.raw.replyMode==='auto'?'Автоотклики · '+provider.raw.queued:provider.raw.replyMode==='draft'?'Черновики · '+(provider.raw.drafts??0):!can?(names.length&&!ok?'Включите источник':'Настройка на компьютере'):srcText();
  const control=can?btn('run',ico(run?'pause':'play',true)+(run?'Пауза':'Запустить'),'run primary'):btn('page','Источники','run secondary','sources');
  return '<div class="status '+(run?(reconnect?'reconnect':''):'paused')+'"><div class="status-copy"><h2><i class="dot"></i>'+esc(stateText)+'</h2><div class="status-sub">'+(provider.raw.replyMode==='draft'||provider.raw.replyMode==='auto'?btn('sf-list',esc(desc)):btn('page',esc(desc),'','sources'))+
    '</div></div>'+control+'</div>'+
    (provider.raw.issue?'<p class="notice">'+esc(provider.raw.issue)+'</p>':'');
}
function metric(id,text,n,key){
  const inner='<span class="metric-name">'+text+'</span> <span class="metric-num"><b>'+esc(n)+'</b>'+art(key)+'</span>';
  return id?btn('metric',inner,'metric',id,label(text+' '+n+' · '+periods[period])):'<div class="metric">'+inner+'</div>';
}
function tile(e,brief=false){
  const answered=e.replied?'<span class="answered" aria-label="Есть отклик">'+ico('check')+'</span>':'';
  const users=contacts(e),nick=username(query);
  const contact=users.find(v=>v===nick)||users.find(v=>nick&&v.startsWith(nick))||users[0];
  const match=!!(contact&&nick&&contact.startsWith(nick));
  const tag=contact&&!brief?'<span class="nickname'+(match?' matched':'')+'">@'+esc(contact)+(users.length>1?' +'+(users.length-1):'')+'</span><span class="middle">·</span>':'';
  return btn('detail','<span class="name-row"><strong>'+esc(title(e))+'</strong>'+
    (e.analysis.budget?'<span class="price">'+money(e.analysis.budget)+'</span>':'')+'</span>'+
    (!brief?'<span class="excerpt">'+esc(e.text)+'</span>':'')+
    '<span class="by">'+tag+'<span class="source">'+esc(e.source||names[e.src])+'</span>'+answered+'<time>'+age(e.when)+'</time></span>','tile'+(brief?' brief':''),e.id);
}
function overview(){
  const t=dash,feed=t.recent;
  return '<div class="overview"><section class="main-col">'+hero()+
    '<div class="heading stats-head">'+picker(period)+btn('stats',ico('bars')+'Статистика','link')+'</div>'+
    '<div class="metrics">'+metric('all','Заявки',t.orders,'inbox')+metric('reply','Отклики',t.replies,'plane')+'</div>'+
    '</section><section class="recent">'+heading('Последние заявки',btn('all','Все','link'))+
    '<div class="stack">'+(feed.slice(0,7).map(e=>tile(e,true)).join('')||empty('Новых заявок пока нет.'))+'</div></section></div>';
}
function statistics(){
  const t=dash;
  const chart=(key,text,total,series)=>'<div class="chart '+key+'"><span>'+text+'</span><strong>'+total+'</strong>'+spark(series,key)+'</div>';
  modal('stats','Статистика',btn('period',periods[period]+ico('down'),'picker')+
    '<div class="charts">'+chart('blue','Заявки',t.orders,t.leads)+chart('indigo','Отклики',t.replies,t.answers)+'</div>'+
    '<div class="group">'+btn('duplicates',ico('copy')+'Дубли<b>'+t.dup+'</b>','pref')+
    btn('rejected',ico('filter')+'Отсеяно<b>'+t.skip+'</b>','pref')+'</div>'+
    '<p class="caption">Отклики учитываются в день отметки.</p>'+btn('journal','Журнал проверок','primary wide','period'));
}

// Each response belongs to a route and a specific set of filters.
let feedPending=false,archive={before:0},searchTimer;
function endSession(){
  sessionEnded=true;provider.token='';provider.raw=null;s=null;dash=null;query='';detailItem=null;
  clearTimeout(searchTimer);dashSerial++;archive={before:0};feedPending=false;
  clearTimeout(toastTimer);$('toast').hidden=true;$('toast').textContent='';names=[];
  if(sheet.open)layers.close(true);
  sheet.replaceChildren();$('dock').replaceChildren();$('head').replaceChildren();
  $('view').innerHTML=empty('Откройте Sales Flow заново через меню бота.');
}
function archiveFooter(){
  if(archive.error)return btn('more','Повторить загрузку','plain wide');
  if(archive.busy)return '<div class="caption center" role="status">Загружаем…</div>';
  if(archive.before)return btn('more','Показать ещё','plain wide');
  if(feedPending)return btn('reload','Обновить список','plain wide');
  return '';
}
function refreshRows(){
  if($('results'))$('results').innerHTML=page==='log'?journalRows():feedItems();
}
function loadArchive(append=false,delay=0,background=false){
  if(!provider.token||!['feed','log'].includes(page)||append&&archive.busy)return;
  clearTimeout(searchTimer);
  const log=page==='log',before=append?archive.before:0;
  const filters=log?{period:logPeriod??3,mode:logFilter}:{period:dateLimit??3,mode,query};
  if(!append){if(!background)s.events=[];feedPending=false}
  const request=archive={before,busy:true,error:false};
  refreshRows();
  searchTimer=setTimeout(async()=>{
    if(request!==archive)return;
    try{
      const data=await provider.page(log?'journal':'orders',{before,...filters});
      if(archive!==request||!provider.token)return;
      s.events=before?[...s.events,...data.items.filter(row=>!s.events.some(e=>row.id===e.id))]:data.items;
      request.before=data.before;
    }catch(error){
      if(!provider.token)return endSession();
      if(error.status===409&&request===archive)return loadArchive();
      request.error=true;
    }finally{
      if(request===archive){
        request.busy=false;
        refreshRows();
        // A revision can arrive between typing a query and receiving its page.
        // Consume it now, even if the user never scrolls or closes a sheet.
        if(!request.error&&feedPending)recheck();
      }
    }
  },delay);
}
function feedItems(){
  const wider=query.trim()&&(dateLimit!=null&&dateLimit!==3||mode!=='all')?
    btn('wider','Искать во всех заявках','plain wide'):'';
  const more=archiveFooter();
  const noData=byName(query)?'Заявок с таким ником нет':query?'Попробуйте другой запрос':mode==='star'?'Нет отложенных заявок за этот период.':mode==='reply'?'За этот период откликов нет.':'За этот период заявок нет.';
  return '<div class="stack">'+(s.events.map(e=>tile(e)).join('')||(!more?empty(noData):''))+'</div>'+wider+more;
}
function empty(text){return '<div class="empty">'+ico('inbox')+'<p>'+esc(text)+'</p></div>'}
function feed(){
  const filters={all:'Все',open:'Без отклика',reply:'Отклики'};
  if(dash.stars||mode==='star')filters.star='На потом';
  return '<form role="search" id="search-form" class="search-field">'+ico('search')+'<input autocomplete="off" autocapitalize="off" spellcheck="false" type="search" enterkeyhint="search" id="search" maxlength="160" placeholder="Текст заявки или @ник" aria-label="Поиск по заявкам и нику Telegram" value="'+esc(query)+'"></form>'+
    seg('filter',filters,mode)+'<div id="results">'+feedItems()+'</div>';
}
function sources(){
  return (page==='home'?heading('Источники'):'<div class="section-name">Включено '+active()+' из '+names.length+'</div>')+
  '<div class="group sources">'+btn('sf-dialogs',ico('radio')+'Добавить источник','pref')+names.map((ch,i)=>{
    const src=provider.raw.sources[i],total=dash.counts[src.id]||0;
    return '<div class="source-row"><span class="folder-icon">'+ico('radio')+'</span><div class="flex"><strong>'+esc(ch)+'</strong><small>'+
      (s.enabled[i]?(src.warning?esc(src.warning):plural(total,['заявка','заявки','заявок'])):'Выключен')+
      '</small></div>'+btn('toggle','','switch',src.id,'role="switch" '+label(ch)+' aria-checked="'+!!s.enabled[i]+'"')+'</div>';
  }).join('')+'</div><div class="section-name">Проверка</div><div class="group">'+
    btn('composer',ico('note')+'Проверить пост','pref')+btn('journal',ico('history')+'Журнал проверок','pref')+
    '</div><p class="caption">Отключение последнего источника остановит поиск.</p>';
}
function journalRows(){
  const more=archiveFooter();
  return '<div class="stack">'+(s.events.map(e=>btn('detail','<span class="by"><strong>'+esc(states[e.status])+'</strong><time>'+dt(e.when)+'</time></span><span class="excerpt">'+esc(e.text)+'</span><small>'+esc(e.source)+'</small>','log-entry',e.id)).join('')||(!more?empty('Нет публикаций с таким результатом.'):''))+'</div>'+more;
}
function journal(){
  return seg('journal-filter',{all:'Все',duplicate:'Дубли',rejected:'Отсеяно',order:'Заявки'},logFilter)+
    '<div id="results">'+journalRows()+'</div>';
}
function settings(){
  const row=(id,ic,title)=>btn(id,ico(ic)+'<span>'+title+'</span><i class="pref-next" aria-hidden="true"></i>','pref');
  return '<div class="section-name">Оформление</div><section class="group prefs">'+seg('theme',{auto:'Авто',light:'Светлая',dark:'Тёмная'},look)+'</section>'+
    '<div class="section-name">Для откликов</div><section class="group">'+
    row('sf-business','note','Коммерческий профиль')+row('sf-w-list','layers','Работы')+'</section>'+
    '<div class="section-name">Управление</div><section class="group">'+
    row('sf-filters','settings','Поиск и отклики')+row('sf-list','plane','Отклики и журнал')+
    (provider.raw.replyMode!=='search'&&provider.raw.replyMode?btn('sf-stop',ico('pause')+'Остановить отклики','pref danger'):'')+
    '</section><div class="section-name">Проверка</div><section class="group">'+
    row('journal','history','Журнал проверок')+row('report','document','Отчёт об оценках')+
    row('info','info','О панели')+'</section>';
}
function render(){
  if(sessionEnded)return;
  header();
  if(!s||!dash){$('view').innerHTML=loadError?empty(loadError)+btn('reconnect','Повторить подключение','wide secondary'):'<div class="loading">Подключаемся…</div>';return}
  $('view').innerHTML=(loadError?'<p class="notice">'+esc(loadError)+'</p>':'')+({home:overview,feed,sources,settings,log:journal})[page]();
  dock();
  const segment=document.querySelector('.seg');
  const current=segment?.querySelector('[aria-pressed=true]');
  if(current&&segment.scrollWidth>segment.clientWidth){
    const c=current.getBoundingClientRect();
    segment.scrollLeft=c.left-segment.getBoundingClientRect().left+(c.width-segment.clientWidth)/2;
  }
  requestAnimationFrame(glass);
}
function route(tab,reset=false,remember=true){
  if(sheet.open)layers.close();
  const previous=page;
  if(remember)scrollPositions.set(page,window.scrollY);
  if(reset){mode='all';query='';dateLimit=null;logFilter='all';logPeriod=null;scrollPositions.clear()}
  clearTimeout(searchTimer);archive={before:0};s.events=[];feedPending=false;page=tab;
  render();window.scrollTo(0,remember&&tab!=='home'?scrollPositions.get(tab)||0:0);
  if(previous!==tab){appear($('view'));appear($('head').querySelector('h1'),3,155)}
  if(tab==='feed'||tab==='log')loadArchive();
}
function back(){
  if(sheet.open)return layers.close();
  if(page==='log')route(logParent);else route('home');
}
function openFeed(kind,limit,search=false,term=''){
  mode=kind;dateLimit=limit;query=term;
  scrollPositions.delete('feed');
  route('feed',false,page!=='feed');
  if(search)$('search')?.focus({preventScroll:true});
}
function modal(type,t,body){
  $('toast').hidden=true;
  const grip=btn('close','<span class="handle"></span>','grip','',label('Закрыть'));
  const exit=type==='flow'?btn('close',ico('close'),'sf-close','',label('Закрыть окно')):'';
  layers.show(type,'<div class="modal-head">'+grip+exit+'<h2 id="modal-heading">'+esc(t)+'</h2></div><div class="modal-body">'+body+'</div>');
}
function choosePeriod(){
  returnStats=sheet.open&&sheet.dataset.kind==='stats';
  const cur=page==='home'?period:page==='log'?logPeriod??3:dateLimit??3;
  modal('period','Период',periods.map((t,i)=>btn('pick',t+(i===cur?ico('check'):''),'choice',i,'aria-pressed="'+(cur===i)+'"')).join(''));
}
function contactPanel(e){
  const users=contacts(e);
  if(!users.length)return '';
  return '<div class="contacts">'+(users.length>1||e.analysis.ambiguous?'<small>В заявке несколько контактов</small>':'')+
    users.map(key=>btn('client','<span>@'+esc(key)+'</span> <span>Все заявки '+ico('back')+'</span>','client',key)).join('')+'</div>';
}
function detail(e){
  const a=e.analysis;
  detailItem=e;
  const order=e.status==='order',rate=e.id>0&&(order||e.status==='rejected');
  const why={order:a.why,duplicate:'Такая публикация уже была. Счётчик заявок не изменился.',rejected:a.why};
  const diagnostic=order?'':' open';
  const actions=e.id>0&&order?'<div class="detail-actions">'+(e.sent?'':btn('reply',ico(e.replied?'check':'plane')+(e.replied?'Снять отметку':'Отметить отклик'),(e.replied?'done':'primary')+' wide',e.id,'aria-pressed="'+!!e.replied+'"'))+
    btn('star',ico('book',e.star)+(e.star?'Отложено':'На потом'),'secondary wide',e.id,'aria-pressed="'+!!e.star+'"')+'</div><small class="center">Отметка отклика отменит ожидающую отправку.</small>':'';
  modal('detail',order?'Заявка':states[e.status],
    '<div class="detail-by"><strong>'+esc(e.source||names[e.src])+'</strong><time>'+dt(e.when)+'</time></div>'+
    (order?'<h3>'+esc(title(e))+'</h3><div class="budget">'+money(a.budget)+'</div>':'')+
    (order?contactPanel(e):'')+'<p class="postbody">'+esc(e.text)+'</p>'+
    (order&&e.replied?'<div class="response-time">'+ico('check')+(e.sent?'Отклик отправлен':'Отклик отмечен')+' · '+dt(e.replied)+'</div>':'')+actions+
    (rate?btn('sf-item',ico('note')+'Оценка и отклик','secondary wide',e.id):'')+
    (rate?'<div class="votes"><span>Вам подходит?</span>'+['yes','no'].map((k,i)=>btn(k,(i?'Мимо':'Подходит'),'vote',e.id,'aria-pressed="'+(e.rating===k)+'"')).join('')+'</div>':'')+
    ((order?'<details'+diagnostic+'><summary>Почему в заявках</summary>':'')+
    '<div class="explain">'+esc(why[e.status])+(order?'<small>'+esc(a.tags.join(' · '))+'</small><small>'+(a.ambiguous?'Несколько контактов':contacts(e).length?'Контакт указан':'Нет прямого контакта')+'</small>':'')+'</div>'+
    (order?'</details>':''))+
    (e.status==='duplicate'&&e.original?btn('original','Показать оригинал','secondary wide',e.original):'')+
    btn('close','Готово','plain wide'));
}
function composer(){
  modal('composer','Проверить пост','<p class="hint">Проверьте, пройдёт ли объявление фильтры. Оно не попадёт в ленту.</p>'+
    '<form id="form"><label for="post">Текст публикации</label><textarea id="post" rows="5" maxlength="4096" required placeholder="Ищу дизайнера для логотипа…"></textarea><p class="error" role="alert"></p>'+
    '<button class="primary wide" type="submit" id="submit" disabled>Проверить</button></form>');
  const form=$('form'),input=$('post'),button=$('submit');
  input.oninput=()=>button.disabled=!input.value.trim();
  form.onsubmit=async ev=>{
    ev.preventDefault();button.disabled=true;
    try{
      const e=decode(await provider.request('preview',{text:input.value}));
      if(form.isConnected&&sheet.open&&!sessionEnded)detail(e);
    }catch{if(!provider.token)return endSession();form.querySelector('.error').textContent='Ошибка проверки. Повторите ещё раз.'}
    finally{button.disabled=false}
  };
}
function info(){
  modal('info','О панели','<p>Поиск продолжается после закрытия Telegram. Чтобы удалить источник, откройте Sales Flow на компьютере.</p>'+
    line('Версия','0.1.11')+line('Последняя заявка',provider.raw.lastLead?dt(provider.raw.lastLead*1000):'Пока нет')+
    line('Уведомление',provider.raw.last?dt(provider.raw.last*1000):'Пока нет')+
    btn('close','Готово','primary wide'));
}
async function review(){
  try{
    const t=await provider.dashboard(3);
    if(sessionEnded||page!=='settings')return;
    const lines=['Sales Flow · За всё время','Заявок — '+t.orders,'Откликов — '+t.replies,
      'Дублей — '+t.dup,'Отсеяно — '+t.skip,'Отложено — '+t.stars,'Оценок — '+t.ratings[0],
      'Лишних в ленте — '+t.ratings[1],'Пропущено заказов — '+t.ratings[2]];
    modal('report','Итоги проверки','<p class="hint">Без текстов заявок и контактов.</p><textarea id="report" aria-label="Результаты проверки" rows="10" readonly>'+esc(lines.join('\n'))+'</textarea>'+
      btn('copy',ico('copy')+'Скопировать отчёт','primary wide'));
  }catch{if(!provider.token)return endSession();note('Не удалось получить отчёт')}
}
async function change(action,id,confirmed=''){
  if(pending)return;
  const op=action==='run'?'run':'source';
  const index=op==='source'?provider.raw.sources.findIndex(src=>src.id===id):-1;
  if(op==='source'&&index<0){note('Список источников изменился');return sync()}
  const source=provider.raw.sources[index],guard=provider.raw.draftGuard;
  const needsConfirmation=guard&&(op==='run'?s.running:source?.enabled&&provider.raw.protectedSources.includes(id));
  if(confirmed&&(!needsConfirmation||guard!==confirmed)){
    note('Состояние изменилось. Проверьте черновики.');
    return sync();
  }
  if(!confirmed&&needsConfirmation){
    const run=op==='run';
    modal('pause',run?'Поставить поиск на паузу?':'Выключить источник?',
      '<p class="notice">'+(run?'Поиск остановится. ':'Источник «'+esc(source.title)+'» будет выключен. ')+
      'Активные черновики будут отменены. Тексты останутся в разделе «Все».</p>'+
      btn('close','Отмена','primary wide')+btn('accept-pause',run?'Поставить на паузу':'Выключить','secondary wide pf-danger',id));
    sheet.dataset.pauseGuard=guard;
    sheet.dataset.pauseAction=action;
    return;
  }
  pending=true;
  editEpoch++;
  if(refreshing)syncNeeded=true;
  try{
    const next=await provider.change(op,index,confirmed);
    if(sessionEnded)return;
    next.events=s.events;s=next;names=provider.raw.sources.map(x=>x.title);loadError='';
    if(op==='source'&&page==='sources'){
      // Keep switch nodes mounted so their thumb transitions and keyboard focus survive.
      const updated=document.createElement('template');
      updated.innerHTML=sources();
      const controls=$('view').querySelectorAll('.switch');
      const replacements=updated.content.querySelectorAll('.switch');
      if(controls.length!==replacements.length||[...controls].some((el,i)=>el.dataset.id!==replacements[i].dataset.id)||$('view').querySelector('.notice'))return render();
      $('view').querySelector('.section-name').textContent=updated.content.querySelector('.section-name').textContent;
      controls.forEach((current,i)=>{
        const next=replacements[i];
        current.setAttribute('aria-checked',next.getAttribute('aria-checked'));
        current.setAttribute('aria-label',next.getAttribute('aria-label'));
        current.previousElementSibling.innerHTML=next.previousElementSibling.innerHTML;
      });
    }else if(page!=='feed'){render();appear($('view').querySelector('.status'),3,155)}
  }catch(err){
    if(!provider.token)return endSession();
    note(err.status===409?'Состояние изменилось на другом устройстве. Обновляем…':err.status===400?err.message:'Связь прервалась. Проверяем состояние…');
    syncNeeded=true;
  }finally{pending=false;if(syncNeeded)sync()}
}
function openJournal(key='all',p=null){
  if(page!=='log')logParent=page;
  scrollPositions.delete('log');logFilter=key;logPeriod=p;route('log');
}
document.addEventListener('click',async ev=>{
  if(ev.target===sheet){
    const r=sheet.getBoundingClientRect();
    if(ev.clientY<r.top||ev.clientY>r.bottom||ev.clientX<r.left||ev.clientX>r.right)layers.close();
    return;
  }
  const b=ev.target.closest('button[data-act]');if(!b)return;
  const {act,id}=b.dataset;
  if(act==='reconnect'&&!sessionEnded&&!refreshing){
    loadError='';render();return sync(!provider.token);
  }
  if(!s||!dash||sessionEnded)return;
  if(act.startsWith('sf-'))return handleFlow(act.slice(3),id);
  if(act==='close')return layers.close();
  if(act==='back')return back();
  if(act==='page'){
    haptic();
    if(page===id){window.scrollTo(0,0);return}
    return route(id);
  }
  if(act==='info')return info();
  if(act==='theme'){
    look=id;try{localStorage.setItem('sf-tone',look)}catch{}theme();return render();
  }
  if(act==='accept-pause'&&sheet.open&&sheet.dataset.kind==='pause'){
    const {pauseGuard,pauseAction}=sheet.dataset;
    layers.close();return change(pauseAction,id,pauseGuard);
  }
  if(act==='run'||act==='toggle'){haptic();return change(act,id)}
  if(act==='reload')return loadArchive();
  if(act==='original'){
    const selected=detailItem;
    try{
      const original=decode(await provider.request('item',{id:Number(id)}));
      if(!sessionEnded&&sheet.open&&selected===detailItem&&sheet.dataset.kind==='detail')detail(original);
    }catch{if(!provider.token)return endSession();note('Оригинал недоступен')}
    return;
  }
  if(act==='client')return openFeed('all',null,false,'@'+id);
  if(act==='wider')return openFeed('all',null,false,query);
  if(act==='more')return loadArchive(true);
  if(act==='journal')return openJournal('all',id==='period'?period:null);
  if(act==='search')return openFeed('all',null,true);
  if(act==='all')return openFeed('all',null);
  if(act==='stats')return statistics();
  
  if(act==='duplicates'||act==='rejected')return openJournal(act==='duplicates'?'duplicate':'rejected',period);
  if(act==='period')return choosePeriod();
  if(act==='pick'){
    if(page==='home'){
      const chosen=Number(id),key=++dashSerial,show=returnStats;
      returnStats=false;
      try{
        const data=await provider.dashboard(chosen);
        if(sessionEnded||key!==dashSerial||!sheet.open||sheet.dataset.kind!=='period')return;
        dash=data;period=chosen;render();
        if(show)return statistics();
      }catch{if(!provider.token)return endSession();note('Не удалось загрузить период')}
    }else{
      if(page==='log')logPeriod=Number(id);else dateLimit=Number(id);
      loadArchive();
    }
    layers.close();render();appear($('results')||$('view').querySelector('.metrics')||$('view').querySelector('.stack'),4,175);return;
  }
  if(act==='metric')return openFeed(id,period);
  if(act==='filter'||act==='journal-filter'){
    if(act==='filter'){
      mode=id;
      if(mode==='star'){dateLimit=null;query=''}
    }else logFilter=id;
    loadArchive();render();appear($('results')||$('view').querySelector('.stack'),4,160);return;
  }
  if(act==='detail'){const item=find(id);if(item)detail(item);return}
  if(['yes','no','star','reply'].includes(act)){
    const selected=detailItem;
    if(pending||!selected||selected.id!==Number(id)||selected.id<=0)return;
    haptic();pending=true;editEpoch++;if(refreshing)syncNeeded=true;
    try{
      let fresh,conflict=false;
      try{fresh=await provider.mark(selected,act)}
      catch(err){
        if(err.status!==409)throw err;
        fresh=decode(await provider.request('item',{id:selected.id}));conflict=true;
      }
      if(sessionEnded)return;
      Object.assign(selected,fresh);
      for(const row of [...dash.recent,...s.events])if(row.id===fresh.id)Object.assign(row,fresh);
      if(sheet.open&&sheet.dataset.kind==='detail'&&detailItem===selected){
        const top=sheet.scrollTop,expanded=sheet.querySelector('details')?.open;
        detail(fresh);
        if(expanded)sheet.querySelector('details').open=true;
        if(conflict)sheet.querySelector('.modal-body').insertAdjacentHTML('afterbegin','<p role="status" class="notice">Заявка изменилась на другом устройстве. Проверьте и повторите действие.</p>');
        sheet.querySelector('[data-act="'+act+'"]')?.focus({preventScroll:true});
        sheet.scrollTop=conflict?0:top;
      }
      const key=++dashSerial;
      const data=await provider.dashboard(period);
      if(sessionEnded||key!==dashSerial)return;
      dash=data;
      if(mode==='star'&&!dash.stars)mode='all';
      if(page==='feed'||page==='log'){
        feedPending=true;
        if(page==='feed'&&mode!=='all')loadArchive();
      }
      render();
    }catch{
      if(!provider.token)return endSession();
      if(sheet.open&&sheet.dataset.kind==='detail'&&sheet.querySelector('.modal-body')){
        sheet.querySelector('.modal-body').insertAdjacentHTML('afterbegin','<p role="alert" class="notice">Нет подтверждения от сервера. Обновите заявку.</p>');
        sheet.scrollTop=0;
      }
      syncNeeded=true;
    }finally{pending=false;if(syncNeeded)sync()}
    return;
  }
  if(act==='composer')return composer();
  if(act==='report')return review();
  if(act==='copy'){
    const el=$('report');
    try{await navigator.clipboard.writeText(el.value);b.textContent='Скопировано'}
    catch{el.focus();el.select();b.textContent='Выделено · Нажмите «Копировать»'}
  }
});
document.addEventListener('input',ev=>{if(ev.target.id==='search'){
  query=ev.target.value;
  loadArchive(false,250);
}});
document.addEventListener('submit',ev=>{if(ev.target.id==='search-form'){ev.preventDefault();$('search').blur()}});
function updateBounds(){
  const stable=tg?.viewportStableHeight;
  if(stable>0)document.documentElement.style.setProperty('--stage',stable+'px');
  const top=(tg?.safeAreaInset?.top||0)+(tg?.contentSafeAreaInset?.top||0);
  const bottom=(tg?.safeAreaInset?.bottom||0)+(tg?.contentSafeAreaInset?.bottom||0);
  document.documentElement.style.setProperty('--top',top+'px');
  document.documentElement.style.setProperty('--bottom',bottom+'px');
  for(const side of ['left','right']){
    const inset=(tg?.safeAreaInset?.[side]||0)+(tg?.contentSafeAreaInset?.[side]||0);
    document.documentElement.style.setProperty('--'+side,inset+'px');
  }
  requestAnimationFrame(glass);
}
function connect(){
  theme();platform.addEventListener('change',theme);
  window.addEventListener('resize',updateBounds);
  if(tg){
    tg.ready();tg.expand();
    if(supports('6.1'))tg.BackButton.onClick(back);
    tg.onEvent('themeChanged',theme);tg.onEvent('viewportChanged',e=>{if(e.isStateStable)updateBounds()});
    if(supports('8.0'))for(const t of ['safeAreaChanged','contentSafeAreaChanged','fullscreenChanged'])tg.onEvent(t,updateBounds);
  }
  updateBounds();
}
function recheck(){
  if(!s||!dash||!feedPending||archive.busy||sheet.open||document.hidden||!['feed','log'].includes(page))return;
  if(window.scrollY<=1||!s.events.length)loadArchive(false,0,true);
  else refreshRows();
}
async function sync(initial=false){
  if(sessionEnded||(!initial&&(!provider.token||document.hidden)))return;
  if(provider.until&&Date.now()>=provider.until)return endSession();
  if(refreshing||pending){syncNeeded=true;return}
  refreshing=true;syncNeeded=false;
  const startedAt=editEpoch;
  try{
    const before=JSON.stringify(provider.raw);
    if(initial&&!provider.token)await provider.authorize(tg?.initData);
    const raw=await provider.snapshot();
    if(!provider.token||sessionEnded||startedAt!==editEpoch)return;
    const changed=!dash||raw.revision!==dash.revision;
    if(changed){
      const key=dashSerial,requestedPeriod=period;
      const data=await provider.dashboard(requestedPeriod);
      if(sessionEnded||startedAt!==editEpoch)return;
      if(key!==dashSerial||period!==requestedPeriod){syncNeeded=true;return}
      dash=data;feedPending=true;
    }
    const next=provider.adopt(raw);
    if(s)next.events=s.events;
    s=next;names=provider.raw.sources.map(x=>x.title);
    const needsRender=!!loadError||before!==JSON.stringify(provider.raw)||changed;
    loadError='';
    if(page==='feed'||page==='log'){
      $('view').querySelector('.notice')?.remove();
      if(page==='feed'&&!!$('view').querySelector('[data-id="star"]')!==!!(dash.stars||mode==='star')){
        if(!$('search')?.matches(':focus'))render();
      }
      recheck();
    }else if(needsRender){
      render();
      if(sheet.open&&sheet.dataset.kind==='stats')statistics();
    }
  }catch(e){
    if(!provider.token){
      if(initial&&(e instanceof TypeError||e.name==='AbortError'||e.status>=500)){
        loadError='Не удалось подключиться. Проверьте сеть и повторите вход.';render();return;
      }
      return endSession();
    }
    if(startedAt!==editEpoch||sessionEnded)return;
    loadError='Нет связи. Подключаемся снова…';
    if((page==='feed'||page==='log')&&$('results')){
      if(!$('view').querySelector('.notice'))$('view').insertAdjacentHTML('afterbegin','<p class="notice" role="status">'+esc(loadError)+'</p>');
    }else render();
  }finally{refreshing=false;if(syncNeeded&&!pending)queueMicrotask(()=>sync())}
}
connect();render();
sync(true);
setInterval(()=>sync(),12000);
document.addEventListener('visibilitychange',()=>sync());
window.addEventListener('online',()=>sync(!provider.token&&!!loadError));
window.addEventListener('scroll',()=>{if(window.scrollY<=1)recheck()},{passive:true});
sheet.addEventListener('close',recheck);
tg?.onEvent?.('activated',()=>sync());
