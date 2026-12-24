'use strict';
const $ = id => document.getElementById(id);
const mini = document.documentElement.dataset.mode === 'mini';
const bridge = mini && window.Telegram?.WebApp;
let launch = mini ? bridge?.initData : location.hash.slice(1);
if (!mini) history.replaceState(null,'','/');
if (bridge) bridge.ready();
$('place').textContent = mini ? 'Управление' : 'Windows · 0.1.3';
let token, state, lastView = '', waiting = false, revision = 0, dialogs = [], qrURL = '', expired = false;
let generation = 0, polling = false, networkError = false, noticeTimer;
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
      stored(null);
      $('content').replaceChildren();
      $('picker').close();
      if(qrURL) URL.revokeObjectURL(qrURL);
      throw new Error(mini?'Откройте панель заново через меню бота.':'Сеанс завершён. Откройте Sales Flow ярлыком на рабочем столе.');
    }
    throw new Error(result.error||'Проверьте соединение.');
  }
  return result;
}
const form=(action,fields,title)=>'<form data-act="'+action+'" autocomplete="off">'+fields+'<button>'+title+icon('arrow')+'</button></form>';
const field=(label,name,type='password',extra='')=>'<label>'+label+'<input required name="'+name+'" type="'+type+'" '+extra+' autocapitalize="off" autocomplete="off" spellcheck="false"></label>';
const keyForm=()=>form('pair',field('API ID','id','text','inputmode="numeric" placeholder="Число из поля App api_id"')+field('API Hash','hash','password','placeholder="32 символа из App api_hash"'),'Показать QR-код');
const botForm=()=>form('bot',field('Токен из BotFather','token'),'Подключить бота');
function wizard(step,title,copy,contents){
  const stages=['Аккаунт Telegram','Бот и группа','Источники заказов'];
  return '<section class="setup"><aside><span class="over">Первый запуск</span><ol>'+
    stages.map((s,i)=>'<li class="'+(i+1===step?'current':i+1<step?'done':'')+'"><i>'+(i+1<step?icon('check'):i+1)+'</i>'+s+'</li>').join('')+
    '</ol><div class="hint">'+icon('shield')+'<span>Ключи Telegram хранятся на этом компьютере.</span></div></aside>'+
    '<article><span class="step">Шаг '+step+' из 3</span><h1>'+title+'</h1><p>'+copy+'</p>'+contents+'</article></section>';
}
function start(s){
  if(s.telegram==='no_api') return wizard(1,'Подключите Telegram','Откройте <a href="https://my.telegram.org/apps" target="_blank" rel="noreferrer">my.telegram.org</a> и скопируйте API ID и API Hash из раздела Credentials. Подойдут те же ключи, что и на Android.',keyForm());
  if(s.telegram==='need_password') return wizard(1,'Облачный пароль',s.passwordError?'Проверьте пароль и попробуйте ещё раз.':'Telegram запрашивает второй фактор. Пароль не сохраняется.',form('password',field('Пароль Telegram','password'),'Войти'));
  if(s.telegram==='qr_wait' && s.qr) return wizard(1,'Войдите по QR-коду','На телефоне откройте Telegram → Настройки → Устройства → Подключить устройство.','<img id="code" alt="QR-код входа в Telegram"><small>Код обновляется автоматически. Никому его не отправляйте.</small>');
  if(s.telegram==='need_login') return wizard(1,'Вход в Telegram',s.owner?'Для продолжения войдите под тем же аккаунтом.':'Подтвердите вход в своём аккаунте с телефона.',form('qr','','Получить QR-код')+(!s.owner?'<details data-name="login-keys"><summary>Изменить API ID и Hash</summary>'+keyForm()+'</details>':''));
  if(!s.owner) return wizard(1,'Подключаемся…','Проверьте доступ к Telegram с этого компьютера. Если QR-код не появляется, сверьте API ID и Hash.','<details data-name="login-keys"><summary>Изменить данные приложения</summary>'+keyForm()+'</details>');
  if(!s.botSaved) return wizard(2,'Подключите бота','Если бот работает на Android, откройте Sales Flow → Настройки → Дополнительно → Остановить службу. Затем закройте приложение на телефоне.',botForm());
  if(!s.group) return wizard(2,'Выберите группу','Добавьте '+(s.bot?'@'+esc(s.bot):'бота')+' в группу для уведомлений. Отправьте <b>/start</b> в самой группе от своего имени. Список обновится автоматически.',
    s.groups.map(g=>'<button class="wide gap" data-act="group" data-id="'+g.id+'">'+esc(g.title)+'</button>').join('')+
    (!s.groups.length?'<div class="hint gap">'+icon('clock')+'Ждём команду в группе</div>':'')+'<details data-name="wizard-bot"><summary>Обновить токен бота</summary>'+botForm()+'</details>');
  if(!s.sources.length) return wizard(3,'Где искать заказы?','Выберите канал или группу, в которой уже состоите. Закрытые группы тоже доступны, если разрешено копирование.',
    '<button class="wide gap" data-act="list">'+icon('plus')+'Выбрать из моих чатов</button>');
  return '';
}
function miniMenu(s){
  const help='<details data-name="menu"><summary>Панель в Telegram</summary><p>Этот шаг можно пропустить. После настройки HTTPS отправьте боту /start в личном чате. Используйте только свой адрес, подключённый к порту 47825 через защищённый туннель. Кнопка появится только у вас.</p>';
  const main=s.menu?'<p>'+esc(s.menu)+'</p><button class="link" data-act="clearMenu">Вернуть стандартное меню</button>':form('menu',field('Адрес Mini App','url','url'),'Добавить кнопку в мой чат');
  return help+main+'</details>';
}
function dashboard(s){
  const count=s.sources.filter(a=>a.enabled).length;
  const last=s.last?new Date(s.last*1000).toLocaleString('ru-RU',{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'}):'';
  const live=s.running&&s.online;
  const status='<section class="status"><div class="hero"><div><span class="mode"><i class="dot '+(live?'live':'')+'"></i>Только поиск</span><h1>'+esc(s.label)+'</h1><p>'+
    (!count?'Включите хотя бы один источник.':last?'Последнее уведомление · '+esc(last):'Автоматические отклики отключены')+'</p></div>'+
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
  return status+'<div class="columns">'+sources+settings+'</div>'+
    (mini?'':'<p class="foot">Вкладку можно закрыть. Команды бота: /status, /pause и /resume.</p>');
}
async function paint(s){
  state=s;
  const html=(s.issue?'<div class="warning">'+esc(s.issue)+'</div>':'')+((!mini&&start(s))||dashboard(s));
  if(html!==lastView){
    const active=document.activeElement;
    const editing=active?.closest('#content form');
    const opened=Array.from(document.querySelectorAll('details[data-name][open]')).map(d=>d.dataset.name);
    // Preserve keyboard focus when a background status update changes the markup.
    const control=active?.closest('#content button[data-act]');
    const disclosure=active?.closest('#content details[data-name] > summary');
    lastView=html;
    $('content').innerHTML=html;
    for(const d of document.querySelectorAll('details[data-name]')) if(opened.includes(d.dataset.name)) d.open=true;
    if(editing&&!waiting){
      const next=document.querySelector('form[data-act="'+editing.dataset.act+'"]');
      if(next){next.replaceWith(editing);active.focus({preventScroll:true});}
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
}
$('query').oninput=filter;
$('close').onclick=()=>$('picker').close();
// Search inputs can consume Escape before the native dialog closes.
$('picker').addEventListener('keydown',e=>{
  if(e.key==='Escape'){e.preventDefault();e.stopPropagation();$('picker').close();}
},true);
async function act(action, data, formNode){
  if(waiting||expired) return;
  if(action==='pair' && (!/^[0-9]{1,10}$/.test(data.id.trim()) || !/^[a-f0-9]{32}$/i.test(data.hash.trim()))){
    notice('Проверьте API ID и API Hash. В первом поле должны быть цифры, во втором — 32 символа.');
    return;
  }
  generation++;
  waiting=true;
  notice();
  $('picker').close();
  document.body.classList.add('wait');
  if(action==='list') notice('Загружаем чаты…');
  try{
    if(action==='run') await paint(await request('run',{running:!state.running}));
    else if(action==='switch'){
      const a=state.sources.find(s=>s.id===data.id);
      if(a) await paint(await request('source',{id:a.id,enabled:!a.enabled}));
    } else {
      if(action==='clearMenu'){
        if(!confirm('Вернуть стандартное меню бота в вашем личном чате?')) return;
        action='menu';data={url:''};
      }else if(action==='menu'&&!confirm('Заменить кнопку меню в вашем личном чате с ботом? Убедитесь, что адрес принадлежит вам.')) return;
      if(action==='remove'&&!confirm('Удалить источник из Sales Flow? Подписка в Telegram сохранится.')) return;
      if(['group','add'].includes(action)) data.id=Number(data.id);
      const result=await request('setup',{action,...data});
      formNode?.reset();
      if(action==='list'){
        notice();
        dialogs=result.dialogs;
        $('query').value='';
        filter();
        $('picker').showModal();
        $('query').focus();
      } else {
        await paint(result);
        if(action==='menu') notice(result.menu?'Кнопка добавлена. Откройте личный чат с ботом.':'Стандартное меню восстановлено.',true);
        if(action==='test') notice('Telegram принял тестовое сообщение. Проверьте группу «'+result.group+'».',true);
        if(action==='bot'&&result.group) notice('Токен обновлён.',true);
      }
    }
  } catch(e){notice(e.message);}
  finally{waiting=false;document.body.classList.remove('wait');}
}
$('content').onsubmit=e=>{
  e.preventDefault();
  act(e.target.dataset.act,Object.fromEntries(new FormData(e.target)),e.target);
};
document.addEventListener('click',e=>{
  const b=e.target.closest('button[data-act]');
  if(b) act(b.dataset.act,{id:b.dataset.id});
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
  }catch(e){networkError=true;notice(expired?e.message:'Сервер недоступен. Повторяем подключение…');}
  finally{polling=false;}
}
(async()=>{
  try{
    if(!mini&&!launch) token=stored();
    if(!token) token=(await request('auth',{value:launch||''})).token;
    launch='';
    stored(token);
    await refresh();
    document.addEventListener('visibilitychange',refresh);
    function tick(){
      if(expired) return;
      refresh();
      setTimeout(tick,mini?12000:state?.group?6000:1600);
    }
    setTimeout(tick,1600);
  }catch(e){$('content').replaceChildren();notice(e.message);}
})();
