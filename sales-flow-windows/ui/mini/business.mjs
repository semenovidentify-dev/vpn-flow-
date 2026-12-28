import {btn,esc,ico} from './ui.mjs';
import {caption,picked} from './workview.mjs';
const $=id=>document.getElementById('biz-'+id);
const act=(action,title,id='',cls='biz-chip',attrs='')=>btn('sf-'+action,title,cls,id,attrs);
const hint=t=>'<p class="hint">'+esc(t)+'</p>';
const input=(key,label,value,max,tag='input',attr='')=>{
  const common=' id="biz-'+key+'" autocomplete="off" maxlength="'+max+'" '+attr;
  return '<label class="sf-field">'+esc(label)+(tag==='textarea'?
    '<textarea'+common+'>'+esc(value)+'</textarea>':'<input'+common+' value="'+esc(value)+'">')+'</label>';
};
const tick=(key,label,value)=>'<label class="sf-tick"><input type="checkbox" id="biz-'+key+'" '+(value?'checked':'')+'>'+esc(label)+'</label>';
const money=n=>n?new Intl.NumberFormat('ru-RU').format(n)+' ₽':'';
const condition=s=>[s.minimum?'от '+money(s.minimum):'',s.days].filter(Boolean).join(' · ');
const foot=(save,title,back)=>'<div class="pf-actions pf-save">'+act(back,'Отмена','','pf-clear')+act(save,title,'','wide primary')+'</div>';
const alertBox='<div class="biz-guard" role="alert" hidden id="biz-guard"><b>Оставить изменения?</b>'+
  hint('Если выйти сейчас, правки не сохранятся.')+act('keep','Продолжить редактирование','','wide primary')+
  act('leave','Выйти без сохранения','','wide pf-danger')+'</div>';
export function brief(r,labels){
  if(!r.topic||!r.draft)return '';
  const name=r.template==='Интерфейс расчёта'?'Интерфейс калькулятора':labels?.[r.topic]||'Заказ';
  return '<div class="biz-brief"><b>'+esc(name)+'</b><span>'+esc(money(r.budget)||(
    {'ставка':'За единицу','валюта':'Другая валюта','проверить сумму':'Уточнить сумму'}[r.payment]||'Бюджет не указан'))+'</span></div>'+
    (r.requirements?.length?'<div class="pf-tags">'+r.requirements.map(t=>'<span>'+esc(t)+'</span>').join('')+'</div>':'');
}
export function controls(id,editable){
  return '<div class="biz-controls">'+(editable?act('write',ico('note')+'Править текст',id):'')+
    act('clip',ico('copy')+'Копировать',id)+'</div><div role="status" data-copied="'+id+'"></div>';
}
export function commercial(show,api,queue,layers){
  const sheet=document.getElementById('sheet');
  let profile,labels,chosen,order,dirty=false,pending=false;
  function reset(){dirty=false;pending=false;profile=labels=chosen=order=null}
  sheet.addEventListener('close',reset);
  function guard(){
    if(!dirty||!$('guard'))return false;
    $('guard').hidden=false;
    $('guard').scrollIntoView({block:'start'});
    $('guard').querySelector('button').focus({preventScroll:true});
    return true;
  }
  sheet.addEventListener('sf-back',e=>{
    if($('form')&&(pending||guard()))e.preventDefault();
  });
  const watch=()=>{
    $('form').onsubmit=e=>e.preventDefault();
    $('form').onfocusin=e=>{
      if(!e.target.matches('input:not([type=checkbox]),textarea,select'))return;
      requestAnimationFrame(()=>{
        if(!e.target.isConnected)return;
        const rect=e.target.getBoundingClientRect();
        const top=sheet.querySelector('.modal-head')?.getBoundingClientRect().bottom||0;
        const bar=sheet.querySelector('.pf-actions')?.getBoundingClientRect().top||innerHeight;
        if(rect.top<top+8||rect.bottom>bar-8)e.target.scrollIntoView({block:'center'});
      });
    };
    $('form').addEventListener('input',e=>{if(e.target.id!=='biz-category')dirty=true});
  };
  function section(){
    const t=profile.services[chosen];
    $('card').innerHTML=tick('active','Готовить отклики по услуге',t.active)+
      input('scope','Задача и объём',t.scope,90,'input','required')+
      input('offer','Типовое предложение',t.offer,280,'textarea','rows="4" required')+
      '<div class="biz-price">'+input('minimum','Минимум, ₽',t.minimum||'',8,'input','type="number" min="0" max="50000000" step="1" inputmode="numeric" placeholder="Не задан"')+
      input('days','Срок',t.days,55,'input','placeholder="По задаче"')+'</div>'+
      tick('confirmed','Условия проверены мной',t.confirmed)+
      '<div class="biz-private" id="biz-status"></div>';
    function badge(){
      $('status').textContent=$('confirmed').checked?'Внутренний минимум для проверки бюджета. Условия можно добавить в текст вручную.':
        'Черновик условий. Сумма и срок видны только вам и не влияют на отбор.';
    }
    badge();
    $('card').oninput=e=>{
      if(['biz-minimum','biz-days','biz-scope'].includes(e.target.id))$('confirmed').checked=false;
      badge();
    };
  }
  function collect(){
    const t=profile.services[chosen];
    for(const k of ['active','confirmed'])t[k]=$(k).checked;
    for(const k of ['scope','offer','days'])t[k]=$(k).value;
    t.minimum=Number($('minimum').value||0);
    for(const k of ['intro','skills','portfolio','contact'])profile[k]=$(k).value;
  }
  function editor(result,selected='presentation',saved=false){
    profile=result.business;labels=result.labels;chosen=selected;order=null;dirty=false;
    show('Коммерческий профиль','<form id="biz-form">'+alertBox+
      (saved?'<div role="status" class="biz-ok">Профиль сохранён</div>':'')+
      '<div class="biz-banner">'+ico('layers')+'<div><b>Мои предложения</b><small>Условия для каждой услуги отдельно</small></div></div>'+
      '<label class="sf-field">Услуга<select id="biz-category">'+Object.entries(labels).map(([v,title])=>
        '<option value="'+esc(v)+'" '+(chosen===v?'selected':'')+'>'+esc(title)+'</option>').join('')+'</select></label>'+
      '<div id="biz-card"></div><details id="biz-about"><summary>О себе, портфолио и контакты</summary>'+
      input('intro','О себе',profile.intro,190,'textarea','rows="3"')+input('skills','Компетенции',profile.skills,280,'textarea','rows="3"')+
      input('portfolio','Портфолио · HTTPS',profile.portfolio,350,'input','type="url" inputmode="url"')+
      input('contact','Контакты',profile.contact,120,'textarea','rows="2"')+
      hint('Можно вставлять по одному фрагменту в редакторе отклика. Работы выбираются из вашей библиотеки.')+'</details>'+
      foot('business-save','Сохранить профиль','exit')+'</form>');
    section();watch();
    $('category').onchange=()=>{
      if(!$('form').reportValidity()){$('category').value=chosen;return}
      collect();chosen=$('category').value;section();
    };
  }
  function writer(item,result){
    order=item;profile=result.business;labels=result.labels;dirty=false;
    const r=order.review,t=profile.services[r.offerTopic||r.topic];
    const canLink=(r.allowedMedia||['link']).includes('link');
    const parts=[['offer','Предложение',t?.offer],['intro','О себе',profile.intro],
      ['skills','Навыки',profile.skills],['portfolio','Портфолио',canLink&&profile.portfolio],
      ['contact','Контакты',canLink&&profile.contact],
      ['terms','Условия',t?.confirmed&&condition(t)?t.scope+' — '+condition(t)+'.':'']].filter(v=>v[2]);
    show('Текст отклика','<form id="biz-form">'+alertBox+brief(r,labels)+
      '<details><summary>Посмотреть заказ</summary><p class="postbody">'+esc(item.text)+'</p></details>'+
      input('body','Сообщение',r.draft,1024,'textarea','rows="6" required')+
      '<div class="biz-count" id="biz-count"></div><small>Вставить из профиля</small><div class="biz-chips">'+
      parts.map(([key,title])=>act('insert',esc(title),key)).join('')+'</div>'+
      (t&&condition(t)?'<div class="biz-private">'+esc((t.confirmed?'Проверено вами':'Черновик условий')+' · '+t.scope+' · '+condition(t))+'</div>':'')+
      (canLink&&r.works?.some(w=>w.file!=='link')?tick('links','Добавить ссылки на кейсы',r.caseLinks!==false):'')+
      '<h3>Сообщение для клиента</h3><div id="biz-final" class="sf-copy"></div>'+
      picked(r,item.id,false)+hint('Сохранение меняет только черновик. Вложения можно заменить после сохранения.')+
      foot('write-save','Сохранить текст','exit')+'</form>');
    watch();
    const update=()=>{
      const msg=caption({...r,draft:$('body').value.trim(),caseLinks:$('links')?.checked??r.caseLinks});
      $('final').textContent=msg;
      $('count').textContent=msg.length+' / 1 024 с учётом ссылок';
      $('count').classList.toggle('pf-danger',msg.length>1024);
      sheet.querySelector('[data-act=sf-write-save]').disabled=!$('body').value.trim()||msg.length>1024;
    };
    $('body').oninput=update;
    if($('links'))$('links').onchange=update;
    sheet.querySelectorAll('[data-act=sf-insert]').forEach(button=>{
      button.onclick=()=>{
        const line=parts.find(([key])=>key===button.dataset.id)[2];
        if(!$('body').value.includes(line)){
          $('body').value=[$('body').value.trim(),line].filter(Boolean).join('\n');
          dirty=true;update();
        }
      };
    });
    update();
  }
  async function copy(item){
    const value=caption(item.review);
    const target=sheet.querySelector('[data-copied="'+item.id+'"]');
    try{await navigator.clipboard.writeText(value);target.textContent='Текст скопирован'}
    catch{
      target.innerHTML='<textarea aria-label="Скопируйте текст" readonly></textarea><small>Текст выделен. Выберите «Копировать».</small>';
      const field=target.querySelector('textarea');field.value=value;field.focus();field.select();
    }
  }
  return async function handle(action,id,current){
    if(action==='keep'){$('guard').hidden=true;return}
    if(action==='exit'&&guard())return;
    if(action==='exit'||action==='leave'){
      dirty=false;
      if(order){queue(current,'all',true);reset()}
      else layers.close();
      return;
    }
    if(action==='clip')return copy(current.items.find(x=>x.id===Number(id)));
    if(action==='business')return editor(await api({action:'business'}));
    if(action==='write'){
      const [result,data]=await Promise.all([api({action:'info',id:Number(id)}),api({action:'business'})]);
      const item=result.items.find(x=>x.id===Number(id));
      if(!item||!['draft','manual'].includes(item.state)||!item.review.draft)throw Error('Черновик недоступен. Обновите список.');
      Object.assign(current.items.find(x=>x.id===item.id),item);
      return writer(item,data);
    }
    if(!['business-save','write-save'].includes(action)||!$('form'))return;
    if($('about')&&$('portfolio').validity.typeMismatch)$('about').open=true;
    if(!$('form').reportValidity())return;
    const form=$('form');
    pending=true;
    if(action==='business-save')collect();
    const all=[...form.elements].filter(el=>!el.disabled);
    all.forEach(el=>el.disabled=true);
    try{
      if(action==='business-save'){
        const result=await api({action,business:profile});editor(result,chosen,true);
      }else{
        const result=await api({action:'rewrite',id:order.id,pickRev:order.review.pickRev||0,
          text:$('body').value,caseLinks:$('links')?.checked??true});
        reset();queue(result,'all',true);
      }
    }finally{pending=false;all.forEach(el=>el.disabled=false)}
  };
}
