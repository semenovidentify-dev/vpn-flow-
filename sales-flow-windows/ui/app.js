'use strict';
const $ = id => document.getElementById(id);
const mini = document.documentElement.dataset.mode === 'mini';
const bridge = mini && window.Telegram?.WebApp;
let launch = mini ? bridge?.initData : location.hash.slice(1);
if (!mini) history.replaceState(null,'','/');
if (bridge) bridge.ready();
$('place').textContent = mini ? 'Управление' : 'Windows · 0.1.11';
let starting=false, started=false, token, state, lastView = '', waiting = false, revision = 0, dialogs = [], qrURL = '', expired = false;
let generation = 0, polling = false, networkError = false, noticeTimer, pendingConfirm = null;
const esc = s => String(s ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'})[c]);
const paths = {
  check:'m5 12 4 4L19 6', plus:'M12 5v14M5 12h14',pause:'M8 5v14M16 5v14',
  play:'M7 4v16l13-8z', close:'M6 6l12 12M6 18 18 6',
  plane:'M3 11 21 3l-4 18-6-6 5-6-8 5z',
  tray:'M4 13h5a3 3 0 0 0 6 0h5M3 13l3-9h12l3 9v7H3z',
  stack:'m3 8 9-5 9 5-9 5zM3 12l9 5 9-5M3 16l9 5 9-5',
  shield:'m12 3 8 3v6q0 5-8 9-8-4-8-9V6zM9 12l2 2 4-5',
  arrow:'M5 12h14m-6-6 6 6-6 6', clock:'M12 7v5l3 2M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0'
};
const icon = name => '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="'+paths[name]+'"/></svg>';
function notice(text='', good=false){
  clearTimeout(noticeTimer);
  $('notice').textContent=text;
  $('notice').className=good?'good':'';
  $('notice').hidden=!text;
  if(good) noticeTimer=setTimeout(()=>notice(),4800);
}
function stored(value){
  if(mini) return;
  try {
    if(value===null) sessionStorage.removeItem('sales-flow-session');
    else if(value) sessionStorage.setItem('sales-flow-session',value);
    else return sessionStorage.getItem('sales-flow-session');
  }catch{ /* Browsers may disable tab storage. The current view still works. */ }
}
async function request(path,data){
  const init={headers:{},signal:AbortSignal.timeout(path==='state'?8000:60000),redirect:'error',cache:'no-store'};
  if(token) init.headers.Authorization='Bearer '+token;
  if(data){
    init.method='POST';
    init.headers['Content-Type']='application/json';
    init.body=JSON.stringify(data);
  }
  let res;
  try { res=await fetch('/api/'+path,init); }
  catch{throw new Error('Сервер не ответил. Проверьте подключение и повторите попытку.');}
  if(res.ok && path==='qr') return res.blob();
  const result=await res.json().catch(()=>({}));
  if(!res.ok){
    if(res.status===401){
      expired=true;
      generation++;
      token=launch='';
      stored(null);
      state=null;dialogs=[];lastView='';
      $('list').replaceChildren();$('query').value='';
      $('confirm-copy').textContent='';
      $('content').replaceChildren();
      closePicker(false);
      cancelConfirm(false);
      if(qrURL) URL.revokeObjectURL(qrURL);
      throw new Error(mini?'Откройте панель заново через меню бота.':'Сеанс завершён. Откройте Sales Flow ярлыком на рабочем столе.');
    }
    if(res.status===409)throw Object.assign(Error('Настройки изменились на другом устройстве. Проверьте текущее состояние.'),{conflict:true});
    throw new Error(result.error||'Проверьте соединение.');
  }
  return result;
}
const form=(action,fields,title)=>'<form data-act="'+action+'" autocomplete="off" novalidate>'+fields+'<p class="form-error" role="alert" hidden></p><button>'+title+icon('arrow')+'</button></form>';
const field=(label,name,type='password',extra='')=>'<label>'+label+'<input required name="'+name+'" type="'+type+'" '+extra+' autocapitalize="off" autocomplete="off" spellcheck="false"></label>';
const keyForm=()=>form('pair',field('API ID','id','text','inputmode="numeric" placeholder="Номер приложения"')+field('API Hash','hash','password','placeholder="32 символа"'),'Показать QR-код');
const botForm=()=>form('bot',field('Токен из BotFather','token','password','placeholder="Токен бота"'),'Подключить бота');
const editKeys=s=>!s.owner?'<details data-name="login-keys"><summary>Изменить API ID и API Hash</summary>'+keyForm()+'</details>':'';
function wizard(step,title,copy,contents){
  const stages=['Аккаунт Telegram','Бот и группа','Источники заказов'];
  return '<section class="setup"><aside><span class="over">Первый запуск</span><ol>'+
    stages.map((s,i)=>'<li '+(i+1===step?'aria-current="step" ':'')+'class="'+(i+1===step?'current':i+1<step?'done':'')+'"><i aria-hidden="true">'+(i+1<step?icon('check'):i+1)+'</i>'+s+'</li>').join('')+
    '</ol><div class="hint">'+icon('shield')+'<span>Ключи Telegram хранятся на этом компьютере.</span></div></aside>'+
    '<article><span class="step">Шаг '+step+' из 3</span><h1>'+title+'</h1><p>'+copy+'</p>'+contents+'</article></section>';
}
function start(s){
  if(s.telegram==='api_error') return wizard(1,'Проверьте API-данные','Telegram отклонил данные приложения. Введите API ID и API Hash заново. Для входа используйте тот же аккаунт.',keyForm());
  if(s.telegram==='no_api') return wizard(1,'Подключите Telegram','Данные приложения доступны на <a href="https://my.telegram.org/apps" target="_blank" rel="noreferrer">my.telegram.org</a>.',keyForm());
  if(s.telegram==='need_password'&&s.checkingPassword) return wizard(1,'Проверяем пароль','Дождитесь ответа Telegram.','');
  if(s.telegram==='qr_wait'&&!s.qr) return wizard(1,'Готовим QR-код','Дождитесь подключения к Telegram.','');
  if(s.telegram==='need_password') return wizard(1,'Облачный пароль',s.passwordError?'Проверьте пароль и попробуйте ещё раз.':'Введите пароль двухэтапной проверки. Мы его не сохраняем.',form('password',field('Пароль Telegram','password'),'Войти')+editKeys(s));
  if(s.telegram==='qr_wait' && s.qr) return wizard(1,'Войдите по QR-коду','На телефоне откройте Telegram → Настройки → Устройства → Подключить устройство.','<img id="code" alt="QR-код входа в Telegram"><small>Код обновляется автоматически. Не пересылайте его другим.</small>'+editKeys(s));
  if(s.telegram==='need_login') return wizard(1,'Вход в Telegram',s.owner?'Для продолжения войдите под тем же аккаунтом.':'Подтвердите вход в своём аккаунте с телефона.',form('qr','','Получить QR-код')+editKeys(s));
  if(!s.owner) return wizard(1,'Подключаемся…','Ожидаем ответ Telegram.','<details data-name="login-keys"><summary>Изменить данные приложения</summary>'+keyForm()+'</details>');
  if(!s.botSaved) return wizard(2,'Подключите бота','Если бот подключён к Sales Flow на другом устройстве, сначала остановите там поиск.',botForm());
  if(!s.group) return wizard(2,'Выберите группу','Добавьте '+(s.bot?'@'+esc(s.bot):'бота')+' в группу для уведомлений. Отправьте <b>/start</b> в самой группе от своего имени. ',
    s.groups.map(g=>'<button class="wide gap" data-act="group" data-id="'+g.id+'">'+esc(g.title)+'</button>').join('')+
    (!s.groups.length?'<div class="hint gap">'+icon('clock')+'Ждём команду в группе</div>':'')+'<details data-name="wizard-bot"><summary>Обновить токен бота</summary>'+botForm()+'</details>');
  if(!s.sources.length) return wizard(3,'Где искать заказы?','Выберите канал или группу в Telegram.',
    '<button class="wide gap" data-act="list">'+icon('plus')+'Выбрать из моих чатов</button>');
  return '';
}
function miniMenu(s){
  const help='<details data-name="menu"><summary>Панель в Telegram</summary><p>Отправьте боту /start в личном чате и укажите свой защищённый адрес. Кнопка появится только у вас.</p>';
  const main=s.menu?'<p>'+esc(s.menu)+'</p><button class="link" data-act="clearMenu">Вернуть стандартное меню</button>':form('menu',field('Адрес панели','url','url','placeholder="https://…"'),'Добавить кнопку в мой чат');
  return help+main+'</details>';
}
function dashboard(s){
  const count=s.sources.filter(a=>a.enabled).length;
  const last=s.last?new Date(s.last*1000).toLocaleString('ru-RU',{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'}):'';
  const live=s.running&&s.online;
  const status='<section class="status"><div class="hero"><div><span class="mode"><i class="dot '+(live?'live':'')+'"></i>'+(s.replyMode==='auto'?'Автоотклики':s.replyMode==='draft'?'Черновики':'Только поиск')+'</span><h1>'+esc(s.label)+'</h1><p>'+
    (!count?'Включите хотя бы один источник.':s.replyMode==='auto'||s.replyMode==='draft'?'Черновики · '+(s.drafts||0)+(s.queued?'   В очереди · '+s.queued:''):last?'Последнее уведомление · '+esc(last):'')+'</p></div>'+
    '<button data-act="run" '+(!s.ready&&!s.running?'disabled':'')+' class="'+(s.running?'light':'')+'">'+icon(s.running?'pause':'play')+(s.running?'Поставить на паузу':'Запустить поиск')+'</button></div>'+
    '<div class="stats"><div><span>За сегодня</span><strong>'+s.today+'</strong></div><div><span>За всё время</span><strong>'+s.total+'</strong></div><div><span>Источники</span><strong>'+count+'<em> / '+s.sources.length+'</em></strong></div></div></section>';
  const sources='<section class="sources"><div class="row'+(!mini?' section-heading':'')+'"><h2>'+icon('stack')+'Источники</h2>'+(!mini?'<button class="soft" data-act="list">'+icon('plus')+'Добавить</button>':'')+'</div><div>'+
    s.sources.map((a,i)=>'<div class="row chat"><div class="label"><div class="avatar tone'+(i%4)+'">'+esc(Array.from(a.title.trim())[0]?.toUpperCase()||'#')+'</div><div class="title">'+esc(a.title)+
    (a.warning&&a.enabled?'<small>'+esc(a.warning)+'</small>':'')+'</div></div><div class="tools"><button class="switch" role="switch" aria-label="'+esc(a.title)+'" aria-checked="'+a.enabled+'" data-act="switch" data-id="'+esc(a.id)+'"></button>'+
    (!mini?'<button title="Удалить источник" aria-label="Удалить источник: '+esc(a.title)+'" data-act="remove" data-id="'+esc(a.id)+'">'+icon('close')+'</button>':'')+'</div></div>').join('')+
    '</div>'+(!s.sources.length?'<p>Добавьте источники на компьютере.</p>':'')+'</section>';
  const settings=mini?'<p class="foot">Можно закрыть панель. Поиск выполняет домашний сервер.</p>':
    '<section class="connections"><div class="section-heading"><h2>'+icon('plane')+'Telegram</h2></div>'+
    '<div class="identity"><small>Аккаунт</small><span>'+(s.username?'@'+esc(s.username):'Личный аккаунт')+'<span class="sr-only"> · '+(s.telegram==='online'?'В сети':'Не подключён')+'</span></span><i aria-hidden="true" class="dot '+(s.telegram==='online'?'connected':'')+'"></i></div>'+
    '<div class="identity"><small>Бот</small><span>'+esc(s.bot?'@'+s.bot:'Подключение…')+'<span class="sr-only"> · '+(s.botOnline?'В сети':'Не подключён')+'</span></span><i aria-hidden="true" class="dot '+(s.botOnline?'connected':'')+'"></i></div>'+
    '<div class="destination"><small>Группа уведомлений</small><div class="title">'+esc(s.group)+'</div><button class="light wide" data-act="test" '+(s.botOnline?'':'disabled')+'>'+icon('tray')+'Отправить тест в группу</button></div>'+
    miniMenu(s)+'<details data-name="bot"><summary>Обновить токен бота</summary>'+botForm()+'</details></section>';
  return status+'<div class="columns">'+sources+settings+'</div>';
}
async function paint(s){
  if(expired)return;
  if(!s||!Array.isArray(s.sources)||!s.telegram&&!mini)throw Error('Панель временно недоступна.');
  state=s;
  const html=(s.issue?'<div class="warning">'+esc(s.issue)+'</div>':'')+((!mini&&start(s))||dashboard(s));
  if(html!==lastView){
    const active=document.activeElement;
    const editing=active?.closest('#content form') || pendingConfirm?.formNode;
    const keep=[...$('content').querySelectorAll('form[data-act]')].filter(f=>f===editing||
      [...f.querySelectorAll('input')].some(i=>i.value));
    const opened=Array.from(document.querySelectorAll('details[data-name][open]')).map(d=>d.dataset.name);
    // Preserve keyboard focus when a background status update changes the markup.
    const control=active?.closest('#content button[data-act]');
    const disclosure=active?.closest('#content details[data-name] > summary');
    lastView=html;
    $('content').innerHTML=html;
    for(const d of document.querySelectorAll('details[data-name]')) if(opened.includes(d.dataset.name)) d.open=true;
    for(const formNode of keep){
      const next=$('content').querySelector('form[data-act="'+formNode.dataset.act+'"]');
      if(next){
        next.replaceWith(formNode);
        if(!waiting&&formNode.contains(active))active.focus({preventScroll:true});
      }
    }
    if(!waiting && !editing){
      const next=control ? [...document.querySelectorAll('#content button[data-act]')].find(b=>b.dataset.act===control.dataset.act && b.dataset.id===control.dataset.id) : disclosure ? [...document.querySelectorAll('#content details[data-name] > summary')].find(d=>d.parentElement.dataset.name===disclosure.parentElement.dataset.name) : null;
      next?.focus({preventScroll:true});
    }
    revision=0;
    if(qrURL) URL.revokeObjectURL(qrURL);
  }
  if($('code') && revision!==s.qr){
    const target=$('code');
    const blob=await request('qr');
    if($('code')===target&&state.qr===s.qr&&blob.size){
      if(qrURL) URL.revokeObjectURL(qrURL);
      qrURL=URL.createObjectURL(blob);
      $('code').src=qrURL;
      revision=s.qr;
    }
  }
}
function filter(){
  const q=$('query').value.toLowerCase().trim();
  const rows=dialogs.filter(d=>d.title.toLowerCase().includes(q));
  $('list').innerHTML=rows.map(d=>'<button class="entry" data-act="add" data-id="'+d.chat_id+'"><span>'+esc(d.title)+'<small>'+(d.kind==='group'?'Группа':'Канал')+'</small></span>'+icon('plus')+'</button>').join('')||(q?'<p>Ничего не найдено. Измените запрос.</p>':'<p>Нет доступных чатов. Проверьте подписку и ограничения копирования.</p>');
  $('result-count').textContent=q&&rows.length?'Найдено · '+rows.length:'';
  $('picker-error').hidden=true;
}
function closePicker(focus=true){
  if($('picker').hidden)return;
  $('picker').hidden=true;
  $('content').hidden=false;
  $('picker-error').hidden=true;
  if(focus) document.querySelector('#content [data-act=list]')?.focus({preventScroll:true});
}
function showPicker(){
  $('query').value='';
  filter();
  $('content').hidden=true;
  $('picker').hidden=false;
  $('query').focus();
}
function cancelConfirm(focus=true){
  const origin=pendingConfirm?.origin;
  pendingConfirm=null;
  $('confirm-action').hidden=true;
  if(focus && origin?.isConnected)origin.focus({preventScroll:true});
}
function openConfirm(action,data,formNode,origin){
  const titles={run:'Поставить поиск на паузу?',switch:'Выключить источник?',remove:'Удалить источник?',menu:'Изменить кнопку в Telegram?',clearMenu:'Вернуть стандартное меню?'};
  notice();
  const source=state.sources.find(s=>s.id===data.id);
  if(action==='remove'&&!source)return;
  const copies={run:'Поиск остановится.',switch:'«'+(source?.title||'')+'» больше не будет проверяться.',remove:'«'+(source?.title||'')+'» больше не будет проверяться. Подписка в Telegram сохранится.',menu:'В вашем личном чате с ботом откроется '+data.url+'. Убедитесь, что адрес принадлежит вам.',clearMenu:'Кнопка Sales Flow исчезнет из вашего личного чата с ботом.'};
  pendingConfirm={action,data,formNode,origin};
  $('confirm-title').textContent=titles[action];
  $('confirm-copy').textContent=copies[action]+(data.draftGuard?' Активные черновики будут отменены. Тексты останутся в разделе «Все».':'');
  $('confirm-yes').textContent=({run:'Поставить на паузу',switch:'Выключить',remove:'Удалить'})[action]||'Подтвердить';
  $('confirm-action').hidden=false;
  $('confirm-action').scrollIntoView({block:'nearest'});
  $('confirm-no').focus({preventScroll:true});
}
function clearFormError(formNode){
  if(!formNode)return;
  const target=formNode.querySelector('.form-error');
  if(target)target.hidden=true;
  for(const input of formNode.querySelectorAll('[aria-invalid]'))input.removeAttribute('aria-invalid');
}
function formError(formNode,text,fieldName){
  if(!formNode){notice(text);return;}
  const target=formNode.querySelector('.form-error');
  if(!target){notice(text);return;}
  target.textContent=text;target.hidden=false;
  if(fieldName){
    const input=formNode.elements.namedItem(fieldName);
    if(input){input.setAttribute('aria-invalid','true');input.focus({preventScroll:true});}
  }
}
function validate(action,data,formNode){
  clearFormError(formNode);
  let name='',message='';
  if(action==='pair'){
    if(!/^[0-9]{1,10}$/.test(data.id.trim()) || Number(data.id)<=0 || Number(data.id)>=2**31){name='id';message='Введите числовой API ID из my.telegram.org.';}
    else if(!/^[a-f0-9]{32}$/i.test(data.hash.trim())){name='hash';message='API Hash должен содержать 32 символа.';}
  }else if(action==='password'&&!data.password){name='password';message='Введите облачный пароль Telegram.';}
  else if(action==='bot'&&!/^[0-9]{5,15}:[A-Za-z0-9_-]{25,100}$/.test(data.token.trim())){name='token';message='Проверьте токен бота в BotFather.';}
  else if(action==='menu'){
    try{
      const url=new URL(data.url.trim());
      if(url.protocol!=='https:'||url.username||url.password||url.port||url.search||url.hash||url.pathname!=='/'||!url.hostname.includes('.')||!/[a-z]{2,63}$/i.test(url.hostname))throw Error('url');
      data.url=url.origin+'/';
    }catch{ name='url';message='Введите собственный HTTPS-адрес без порта, пути или параметров.';}
  }
  if(message){formError(formNode,message,name);return false;}
  return true;
}
$('query').oninput=filter;
$('close').onclick=()=>closePicker();
$('confirm-no').onclick=()=>cancelConfirm();
$('confirm-yes').onclick=()=>{
  const next=pendingConfirm;
  if(!next)return;
  cancelConfirm(false);
  act(next.action,next.data,next.formNode,true,next.origin);
};
document.addEventListener('click',e=>{if(!e.target.closest('#help'))$('help').open=false});
document.addEventListener('keydown',e=>{
  if(e.key==='Escape'&&$('help').open){$('help').open=false;$('help').querySelector('summary').focus();return}
  if(e.key!=='Escape')return;
  if(pendingConfirm){e.preventDefault();cancelConfirm();}
  else if(!$('picker').hidden){e.preventDefault();closePicker();}
},true);
async function act(action, data, formNode, confirmed=false, origin=null){
  if(waiting||expired) return;
  if(!confirmed)cancelConfirm(false);
  if(!confirmed&&!validate(action,data,formNode))return;
  if(!confirmed&&state?.draftGuard){
    const protectedSource=state.protectedSources.includes(data.id);
    if((action==='run'&&state.running)||(action==='remove'&&protectedSource)||
       (action==='switch'&&protectedSource&&state.sources.some(s=>s.id===data.id&&s.enabled))){
      data.draftGuard=state.draftGuard;
    }
  }
  if(!confirmed&&(data.draftGuard||['remove','menu','clearMenu'].includes(action))){openConfirm(action,data,formNode,origin);return;}
  generation++;
  waiting=true;
  notice();
  if(action!=='add')closePicker(false);
  document.body.classList.add('wait');
  if(action==='list') notice('Загружаем чаты…');
  try{
    if(action==='run'){
      const previous=confirmed||state.running;
      await paint(await request('run',{running:!previous,previous,draftGuard:data.draftGuard}));
    }
    else if(action==='switch'){
      const a=state.sources.find(s=>s.id===data.id);
      if(a){
        const previous=confirmed||a.enabled;
        await paint(await request('source',{id:a.id,enabled:!previous,previous,draftGuard:data.draftGuard}));
      }
    } else {
      if(action==='clearMenu'){action='menu';data={url:''};}
      if(['group','add'].includes(action)) data.id=Number(data.id);
      const result=await request('setup',{action,...data});
      formNode?.reset();
      if(action==='list'){
        notice();
        dialogs=result.dialogs;
        showPicker();
      } else {
        if(action==='add')closePicker(false);
        await paint(result);
        if(action==='menu') notice(result.menu?'Кнопка добавлена. Откройте личный чат с ботом.':'Стандартное меню восстановлено.',true);
        if(action==='test') notice('Тест отправлен в группу «'+result.group+'».',true);
        if(action==='bot'&&result.group) notice('Токен обновлён.',true);
      }
    }
  } catch(e){
    if(e.conflict){notice(e.message);setTimeout(refresh,0)}
    else if(expired)notice(e.message);
    else if(action==='add'&&!$('picker').hidden){$('picker-error').textContent=e.message;$('picker-error').hidden=false;}
    else if(formNode?.isConnected)formError(formNode,e.message);
    else notice(e.message);
  }
  finally{waiting=false;document.body.classList.remove('wait');}
}
$('content').onsubmit=e=>{
  e.preventDefault();
  act(e.target.dataset.act,Object.fromEntries(new FormData(e.target)),e.target,false,e.submitter);
};
$('content').addEventListener('input',e=>{
  const owner=e.target.closest('form');
  if(owner){clearFormError(owner);if(pendingConfirm?.formNode===owner)cancelConfirm(false);}
});
document.addEventListener('click',e=>{
  const b=e.target.closest('button[data-act]');
  if(b?.dataset.act==='reconnect')return connect();
  if(b) act(b.dataset.act,{id:b.dataset.id},null,false,b);
});
async function refresh(){
  if(waiting||expired||polling||document.hidden) return;
  const g=generation;
  polling=true;
  try{
    const s=await request('state');
    if(g===generation){
      if(networkError) notice();
      networkError=false;
      await paint(s);
    }
  }catch(e){
    if(expired){notice(e.message);return}
    if(g===generation){
      networkError=true;
      notice('Нет связи с Sales Flow. Пробуем подключиться…');
      if(!state)retry();
    }
  }
  finally{polling=false;}
}
function retry(){
  if(!expired&&!state){
    lastView='';
    $('content').innerHTML='<section class="retry-card"><h1>Не удалось подключиться</h1><p>Проверьте, запущен ли Sales Flow на компьютере.</p><button data-act="reconnect">Попробовать снова</button></section>';
  }
}
function tick(){
  if(expired)return;
  refresh();
  setTimeout(tick,mini?12000:state?.group&&state?.telegram==='online'?6000:1600);
}
async function connect(){
  if(starting||expired||polling)return;
  starting=true;
  notice();
  try{
    if(!mini&&!launch&&!token)token=stored();
    if(!token)token=(await request('auth',{value:launch||''})).token;
    if(!token)throw Error('Вход не подтверждён.');
    launch='';stored(token);
    if(!started){
      started=true;
      document.addEventListener('visibilitychange',refresh);
      setTimeout(tick,1600);
    }
    await refresh();
  }catch(e){
    if(expired)notice(e.message);else retry();
  }finally{starting=false}
}
window.addEventListener('online',()=>{if(token)refresh();else if(!expired&&launch)connect()});
connect();
