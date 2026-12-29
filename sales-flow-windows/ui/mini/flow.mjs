import {commercial,brief,controls} from './business.mjs';
import {portfolio} from './works.mjs';
import {caption,picked} from './workview.mjs';
import {esc,btn,dt} from './ui.mjs';

const modes={search:'Только поиск',draft:'Черновики с подтверждением',auto:'Автоотклики'};
const states={...modes,rewrite:'Правка текста',business:'Профиль',portfolio:'Работы',approve:'Подтверждение',draft:'Черновик',queued:'В очереди',manual:'Вручную',sending:'Запрос отправлен',
  cancelled:'Отменено',uncertain:'Проверить диалог',sent:'Отправлено',blocked:'Ограничение',
  rejected:'Отсеяно',stale:'Старая заявка',source:'Источники',invite:'Приглашение'};
const joins={pending:'Заявка на вступление отправлена. После одобрения проверьте ссылку повторно или выберите чат из списка.',
  revoked:'Ссылка отозвана или истекла.',unknown:'Статус не подтверждён. Проверьте свои чаты в Telegram.',
  added:'Источник подключён. Читаем только новые сообщения при включённом поиске.',exists:'Источник уже подключён.'};
const call=(a,t,id='',cls='secondary')=>btn('sf-'+a,esc(t),cls+' wide',id);
const hint=t=>'<p class="caption">'+esc(t)+'</p>';
const field=(key,label,value,limits='')=>'<label class="sf-field">'+esc(label)+'<input autocomplete="off" id="sf-'+key+'" '+
  (limits?'type="number" inputmode="numeric" step="1" required '+limits:'maxlength="750"')+' value="'+esc(value)+'"></label>';
const tick=(key,t,v,on)=>'<label class="sf-tick"><input name="'+key+'" type="checkbox" value="'+esc(v)+'" '+(on?'checked':'')+'>'+esc(t)+'</label>';
export function flow(provider,modal,layers,sync,endSession){
  let current,confirm,ruleDraft,invites=[],busy=false;
  const $=k=>document.getElementById('sf-'+k);
  // A slow request must not reopen an old dialog after the owner has left it.
  let epoch=0,ruleEdits=false,savingRules=false;
  const sheet=document.getElementById('sheet');
  const stale=Symbol('dismissed');
  sheet.addEventListener('close',()=>{epoch++;busy=ruleEdits=savingRules=false;current=confirm=ruleDraft=null;invites=[]});
  sheet.addEventListener('sf-back',ev=>{
    if(confirm?.mode&&sheet.querySelector('[data-act="sf-arm"]')){
      ev.preventDefault();
      if(!busy)handle('back-rules');
      return;
    }
    if(!$('rule-guard'))return;
    if(savingRules||ruleEdits){
      ev.preventDefault();
      if(!savingRules){
        $('rule-guard').hidden=false;
        $('rule-guard').querySelector('button').focus({preventScroll:true});
        sheet.scrollTop=0;
      }
    }
  });
  async function request(path,data){
    const stamp=epoch;
    try{return await provider.request(path,data)}
    finally{if(stamp!==epoch&&provider.token)throw stale}
  }
  const api=d=>request('outbox',d);
  const member=d=>request('membership',d);
  const show=(t,body)=>{modal('flow',t,'<div class="sf-flow">'+body+'<p class="error" role="alert" id="sf-error"></p></div>');
    // Keep alerts above the sticky save controls, including when a network
    // failure arrives after the request has already committed.
    const actions=sheet.querySelector('.pf-actions');
    if(actions&&$('error'))actions.before($('error'));
    works.hydrate()};
  const works=portfolio(provider,show,result=>queue(result,'all',true),endSession);
  const business=commercial(show,api,queue,layers);
  const done=async()=>{layers.close();await sync()};
  function editor(result){
    current=result;
    const p=result.profile;
    show('Поиск и отклики', '<form id="sf-options"><div id="sf-rule-guard" class="biz-guard" hidden role="alert"><b>Выйти без сохранения?</b>'+
      call('continue-rules','Продолжить редактирование','','primary')+call('discard-rules','Выйти без сохранения','','pf-danger')+'</div>'+
      '<label class="sf-field">Режим<select id="sf-mode">'+Object.entries(modes).map(([v,n])=>
      '<option value="'+v+'" '+(v==='auto'?'disabled hidden ':'')+(v===p.mode?'selected':'')+'>'+n+'</option>').join('')+'</select></label>'+
      '<p class="hint" id="sf-mode-note"></p>'+
      '<h3>Направления</h3><div class="rule-services">'+Object.entries(result.labels).map(([v,n])=>tick('services',n,v,p.services.includes(v))).join('')+'</div>'+
      '<h3>Условия заказа</h3>'+field('minimum','Минимум за проект, ₽',p.minimum,'min="0" max="50000000"')+
      tick('unknown','Показывать без точной суммы','yes',p.unknown)+tick('remote','Исключать офис и встречи','yes',p.remote)+
      field('locations','Города или регионы',p.locations.join(', '))+field('include','Любое из слов',p.include.join(', '))+
      field('exclude','Исключить слова',p.exclude.join(', '))+
      hint('Вводите через запятую. Удалённые заказы доступны из любого региона.')+
      '<section id="sf-delivery"><h3>Лимиты отправки</h3><div class="biz-price">'+
      field('hour','В час, до 3',p.hour,'min="1" max="3"')+field('day','В сутки, до 10',p.day,'min="1" max="10"')+'</div><h3>Разрешённые источники</h3>'+
      hint('Отметьте чаты, где разрешены отклики. Без выбора доступны только черновики.')+
      provider.raw.sources.filter(s=>s.enabled).map(s=>tick('sources',s.title,s.id,p.sources.includes(s.id))).join('')+
      hint('Между отправками — 5 минут. Повторный контакт возможен через 30 дней.')+'</section>'+
      '<div class="pf-actions pf-save">'+call('save','Сохранить','','primary')+'</div></form>');
    const update=()=>{
      const draft=$('mode').value==='draft';
      $('delivery').hidden=!draft;
      for(const field of $('delivery').querySelectorAll('input'))field.disabled=!draft;
      $('mode-note').textContent=draft?'Каждую отправку подтверждаете вы.':'Подходящие заказы появятся в ленте.';
    };
    update();
    $('options').oninput=()=>{ruleEdits=true;update()};
    $('mode').onchange=update;
    $('options').onsubmit=e=>e.preventDefault();
  }
  function options(){
    const items=name=>[...$('options').querySelectorAll('input[name="'+name+'"]:checked')].map(e=>e.value);
    const profile={mode:$('mode').value,services:items('services'),sources:items('sources'),rev:current.profile.rev,
      remote:!!items('remote').length,unknown:!!items('unknown').length};
    if(!profile.services.length)throw Error('Выберите хотя бы одно направление.');
    for(const k of ['locations','include','exclude'])profile[k]=[...new Set($(k).value.split(',').map(s=>s.trim()).filter(Boolean))];
    profile.threshold=current.profile.threshold;
    for(const k of ['hour','day','minimum'])profile[k]=Number($(k).value);
    ruleDraft={...profile};
    if(profile.mode==='search'){
      profile.sources=[];profile.hour=current.profile.hour;profile.day=current.profile.day;
    }
    return profile;
  }
  function humanReason(value){
    return (value||'').split(' · ').filter(t=>t!=='Нет разрешения на автоотклик'&&t!=='Ниже порога')
      .map(t=>t==='Нет единственного явного ЛС автору'?'Уточните способ связи':t).filter(Boolean).join(' · ');
  }
  function historyRow(e){
    const reason=humanReason(joins[e.reason]||e.reason);
    const title=states[e.action]||'Действие';
    const body='<span><small>'+esc(dt(e.ts*1000))+'</small><b>'+esc(title)+'</b>'+
      (reason&&reason!==title?'<span>'+esc(reason)+'</span>':'')+'</span>';
    return e.lead?btn('sf-item',body+'<i class="pref-next" aria-hidden="true"></i>','sf-history',e.lead):
      '<div class="sf-history">'+body+'</div>';
  }
  function review(x){
    const r=x.review;
    const tags=[r.format!=='не указан'&&r.format,r.region,r.urgent?'Срочно':''].filter(Boolean);
    const reason=x.state==='manual'?humanReason(x.why):x.why;
    const status=states[x.state]||'Проверка';
    return '<div class="sf-review"><div class="review-head"><span>'+esc(x.source)+'</span><b>'+esc(status)+'</b></div>'+
      brief(r,current.labels)+(tags.length?'<small>'+esc(tags.join(' · '))+'</small>':'')+
      '<p class="postbody">'+esc(x.text)+'</p>'+
      (reason&&!['draft','queued','search'].includes(x.state)?hint(reason):'')+
      (r.draft?'<h3>Ваш отклик</h3><div class="sf-copy">'+esc(caption(r))+'</div>'+controls(x.id,['draft','manual'].includes(x.state)):'')+
      (r.draft&&['draft','manual','queued'].includes(x.state)?picked(r,x.id,x.state!=='queued'):'')+
      (r.target?hint('Получатель · @'+r.target):'')+
      (x.state==='draft'?call('ask','Проверить перед отправкой',x.id,'primary'):'')+
      (x.state==='queued'?hint('Отправка не раньше '+dt(x.due)+'.'):'')+
      (['queued','draft','manual'].includes(x.state)?call('cancel',x.state==='manual'?'Завершить проверку':'Отменить',x.id):'')+'</div>';
  }
  function queue(result,view='active',single=false){
    current=result;
    const p=result.profile;
    const actions='<div class="seg sf-tabs" role="group" aria-label="Отклики">'+
      [['active','list','Проверка'],['all','all','Все'],['events','events','Журнал']].map(([key,act,name])=>
        btn('sf-'+act,name,'','','aria-pressed="'+(view===key)+'"')).join('')+'</div>';
    const cards=view==='events'?result.events.map(historyRow).join(''):result.items.map(review).join('');
    show('Отклики','<div class="sf-tools"><small>'+esc(modes[p.mode])+'</small>'+
      (p.mode==='search'?'':btn('sf-stop','Остановить','pf-danger','','aria-label="Остановить все отклики"'))+'</div>'+
      (result.pause>Date.now()?hint('Ограничение Telegram до '+dt(result.pause)):'')+
      (single?'':actions)+(cards||hint(single?'Для этой заявки нет черновика.':view==='events'?'Пока нет событий.':view==='active'?'Нет откликов для проверки.':'Откликов пока нет.'))+
      (result.before?call(view==='active'?'list':view,'Следующие записи',result.before):'')+(single?actions:''));
  }
  function join(result){
    if(joins[result.result])return show('Источники',hint(joins[result.result])+call('dialogs','Мои чаты'));
    confirm=result;
    const titles={add:'Добавить источник',request:'Отправить заявку',join:'Вступить и добавить'};
    show(titles[result.result],'<h3>'+esc(result.title)+'</h3>'+hint(result.result==='add'?
      'Поиск будет читать новые публикации. Ответы для этого источника выключены.':
      'Действие будет выполнено с вашего личного аккаунта Telegram. Продолжайте только при наличии права на вступление.')+
      call('join',titles[result.result],'','primary')+call('dismiss','Отмена'));
  }
  async function handle(act,id){
    if(act.startsWith('w-'))return works.handle(act.slice(2),id,current?.items||[]);
    if(busy && act!=='stop')return;
    busy=true;
    const generation=epoch;
    try{
      if(['filters','item','list','all','events','dialogs','business'].includes(act)&&!sheet.open){
        show(act==='dialogs'?'Источники':act==='filters'?'Поиск и отклики':act==='business'?'Коммерческий профиль':'Отклики','<p class="hint" role="status">Загружаем…</p>');
      }
      if(['business','business-save','write','write-save','clip','keep','leave','exit'].includes(act))return await business(act,id,current);
      if(act==='dismiss')return layers.close();
      if(act==='filters')return editor(await api({action:'info'}));
      if(act==='continue-rules'){$('rule-guard').hidden=true;return}
      if(act==='discard-rules'){ruleEdits=false;return layers.close()}
      if(act==='back-rules'){const loaded=current;editor({...loaded,profile:ruleDraft||confirm});current=loaded;ruleEdits=true;return}
      if(act==='save'){
        if(!$('options').reportValidity())return;
        const p=options();
        if(p.mode==='auto')throw Error('Выберите режим черновиков.');
        const same=Object.keys(p).every(k=>Array.isArray(p[k])?
          p[k].length===current.profile[k].length&&p[k].every(i=>current.profile[k].includes(i)):
          p[k]===current.profile[k]);
        if(same){ruleEdits=false;return layers.close()}
        const changing=current.profile.mode==='draft';
        if(p.mode==='search'&&!changing){
          savingRules=true;
          try{await api({action:'save',profile:p,confirm:''});ruleEdits=false}
          finally{savingRules=false}
          return done();
        }
        const names=provider.raw.sources.filter(s=>p.sources.includes(s.id)).map(s=>s.title);
        confirm=p;
        show('Подтвердите изменения','<h3>'+esc(modes[p.mode])+'</h3>'+
          (p.mode==='draft'?hint(names.length?names.join(', ')+' · до '+p.hour+' в час и '+p.day+' в сутки.':'Без отправки. Можно редактировать и копировать текст.'):'')+
          (changing?'<p class="notice">После изменения правил прежние черновики и отложенные отправки будут отменены.</p>':'')+
          (p.mode==='draft'?hint('Текст и получателя вы проверите до отправки.'):'')+
          call('arm',p.mode==='draft'?'Сохранить и включить черновики':'Перейти к поиску','','primary')+call('back-rules','Вернуться к настройкам'));
        return;
      }
      if(act==='arm'){
        await api({action:'save',profile:confirm,confirm:confirm.mode==='draft'?'allow-draft':''});
        ruleEdits=false;confirm=ruleDraft=null;return done();
      }
      if(act==='item')return queue(await api({action:'info',id:Number(id)}),'all',true);
      if(['list','events','all'].includes(act)){
        const view=act==='list'?'active':act;
        return queue(await api({action:'info',before:Number(id||0),view}),view);
      }
      if(act==='ask'){
        const x=current.items.find(r=>r.id===Number(id));
        show('Подтвердить отправку',hint('Получатель · @'+x.review.target)+
          '<div class="sf-copy">'+esc(caption(x.review))+'</div>'+controls(x.id,true)+picked(x.review,id,false)+hint('Проверьте, что автор и правила чата разрешают личный ответ.')+
          call('approve','Подтверждаю отправку',id,'primary')+call('list','Назад'));return;
      }
      if(['approve','cancel','stop'].includes(act)){
        const result=await api(act==='stop'?{action:act}:{action:act,id:Number(id),rev:current.profile.rev,
          ...(act==='approve'?{pickRev:current.items.find(x=>x.id===Number(id)).review.pickRev||0}:{})});
        await sync();if(epoch===generation&&provider.token)return queue(result);return;
      }
      if(act==='dialogs'){
        const result=await member({action:'list'});
        invites=result.dialogs;
        show('Добавить источник',call('invite','По приглашению')+result.pending.map(x=>'<strong>'+esc(x.title)+'</strong>'+hint(joins[x.state])).join('')+
          hint('Ваши группы и каналы')+
          (invites.map((v,i)=>call('choose',v.title,i)).join('')||hint('Новых доступных чатов нет.')));
        return;
      }
      if(act==='choose')return join({...invites[Number(id)],result:'add'});
      if(act==='invite')return show('Приглашение',field('link','Ссылка из Telegram','')+hint('Вступление потребует вашего подтверждения.')+call('check','Проверить','','primary'));
      if(act==='check'){
        const link=$('link').value.trim();
        return join(await member({action:'check',link}));
      }
      if(act==='join'){
        const result=await member({action:'confirm',ticket:confirm.ticket,consent:confirm.result});
        confirm=null;await sync();if(epoch===generation&&provider.token)return join(result);return;
      }
    }catch(e){
      if(e===stale)return;
      if(!provider.token)return endSession();
      if(!$('error'))show('Sales Flow','');
      if($('error')){$('error').textContent=e.status===409?'Данные изменились на другом устройстве. Скопируйте свои правки и откройте запись заново.':e.name==='AbortError'||e instanceof TypeError?'Нет связи с сервером. Проверьте результат перед повтором.':e.message;$('error').scrollIntoView({block:'center'})}
    }finally{if(generation===epoch)busy=false}
  }
  return handle;
}
