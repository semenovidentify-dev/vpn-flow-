'use strict';
const $ = id => document.getElementById(id);
const mini = document.documentElement.dataset.mode === 'mini';
const bridge = mini && window.Telegram?.WebApp;
let launch = mini ? bridge?.initData : location.hash.slice(1);
if (!mini) history.replaceState(null,'','/');
if (bridge) bridge.ready();
$('place').textContent = mini ? 'Управление' : 'Windows · Сервер';
let token, state, lastView = '', waiting = false, revision = 0, dialogs = [], qrURL = '', expired = false;
const esc = s => String(s ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'})[c]);
function notice(text=''){
  $('notice').textContent=text;
  $('notice').hidden=!text;
}
async function request(path,data){
  const init={headers:{},signal:AbortSignal.timeout(60000),redirect:'error',cache:'no-store'};
  if(token) init.headers.Authorization='Bearer '+token;
  if(data){
    init.method='POST';
    init.headers['Content-Type']='application/json';
    init.body=JSON.stringify(data);
  }
  const res=await fetch('/api/'+path,init);
  if(res.ok && path==='qr') return res.blob();
  const result=await res.json();
  if(!res.ok){
    if(res.status===401){
      expired=true;
      $('content').replaceChildren();
      $('picker').close();
      if(qrURL) URL.revokeObjectURL(qrURL);
    }
    throw new Error(result.error||'Проверьте соединение.');
  }
  return result;
}
const form=(action,fields,title)=>'<form data-act="'+action+'" autocomplete="off">'+fields+'<button>'+title+'</button></form>';
const field=(label,name,type='password')=>'<label>'+label+'<input required name="'+name+'" type="'+type+'" autocapitalize="off" autocomplete="off" spellcheck="false"></label>';
const keyForm=()=>form('pair',field('API ID','id','text')+field('API Hash','hash'),'Показать QR-код');
const botForm=()=>form('bot',field('Токен из BotFather','token'),'Подключить бота');
function start(s){
  const one='<section class="wizard"><span class="eyebrow">Шаг 1 из 3 · Telegram</span>';
  const two='<section class="wizard"><span class="eyebrow">Шаг 2 из 3 · Уведомления</span>';
  const three='<section class="wizard"><span class="eyebrow">Шаг 3 из 3 · Источники</span>';
  if(s.telegram==='no_api') return one+'<h1>Подключите Telegram</h1><p>Возьмите данные своего приложения на <a href="https://my.telegram.org/apps" target="_blank" rel="noreferrer">my.telegram.org</a>. Вводите их только на этом компьютере.</p>'+keyForm()+'</section>';
  if(s.telegram==='need_password') return one+'<h1>Облачный пароль</h1><p>'+(s.passwordError?'Проверьте пароль и попробуйте ещё раз.':'Telegram запрашивает второй фактор. Пароль не сохраняется.')+'</p>'+form('password',field('Пароль Telegram','password'),'Войти')+'</section>';
  if(s.telegram==='qr_wait' && s.qr) return one+'<h1>Войдите по QR-коду</h1><img id="code" alt="QR-код входа в Telegram"><p>На телефоне откройте Telegram → Настройки → Устройства → Подключить устройство. Не отправляйте этот код другим людям.</p></section>';
  if(s.telegram==='need_login') return one+'<h1>Вход в Telegram</h1><p>Подтвердите вход в своём аккаунте с телефона.</p>'+form('qr','','Получить QR-код')+(!s.owner?'<details><summary>Изменить API ID и Hash</summary>'+keyForm()+'</details>':'')+'</section>';
  if(!s.owner) return one+'<h1>Подключаемся…</h1><p>Для входа нужен доступ к Telegram с этого компьютера. Если связь не появляется, проверьте сеть и данные приложения.</p><details><summary>Изменить API ID и Hash</summary>'+keyForm()+'</details></section>';
  if(!s.botSaved) return two+'<h1>Подключите бота</h1><p>Перед подключением остановите службу Sales Flow на Android. Два устройства не смогут одновременно получать команды одного бота.</p>'+botForm()+'</section>';
  if(!s.group) return two+'<h1>Выберите группу</h1><p>Добавьте бота '+(s.bot?'@'+esc(s.bot):'')+' в группу для заказов. В самой группе отправьте <b>/start</b> от своего имени. Список обновится автоматически.</p>'+s.groups.map(g=>'<button class="wide group" data-act="group" data-id="'+g.id+'">'+esc(g.title)+'</button>').join('')+'<details><summary>Обновить токен бота</summary>'+botForm()+'</details></section>';
  if(!s.sources.length) return three+'<h1>Где искать заказы?</h1><p>Выберите канал или группу, в которой уже состоите. Закрытые группы тоже доступны, если разрешено копирование.</p><button class="wide group" data-act="list">Выбрать из моих чатов</button></section>';
  return '';
}
function miniMenu(s){
  const help='<details><summary>Панель в Telegram</summary><p>Этот шаг можно пропустить. После настройки HTTPS отправьте боту /start в личном чате. Используйте только свой адрес, подключённый к порту 47825 через защищённый туннель. Кнопка появится только у вас.</p>';
  const main=s.menu?'<p>Подключено · '+esc(s.menu)+'</p><button class="link" data-act="clearMenu">Вернуть стандартное меню</button>':form('menu',field('Адрес Mini App','url','url'),'Добавить кнопку в мой чат');
  return help+main+'</details>';
}
function dashboard(s){
  const count=s.sources.filter(a=>a.enabled).length;
  const last=s.last?new Date(s.last*1000).toLocaleString('ru-RU',{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'}):'';
  return '<section><div class="hero"><div><span class="eyebrow"><i class="dot '+(s.running&&s.online?'live':'')+'"></i>Только поиск</span><h1>'+esc(s.label)+'</h1><p>'+(last?'Последнее уведомление · '+esc(last):'Отклики клиентам отключены')+'</p></div><button data-act="run" '+(!s.ready&&!s.running?'disabled':'')+' class="'+(s.running?'light':'')+'">'+(s.running?'Поставить на паузу':'Запустить поиск')+'</button></div>'+
  '<div class="stats"><div><small>За сегодня</small><strong>'+s.today+'</strong></div><div><small>За всё время</small><strong>'+s.total+'</strong></div><div><small>Источники</small><strong>'+count+' / '+s.sources.length+'</strong></div></div></section>'+
  '<section><div class="row"><h2>Источники</h2>'+(!mini?'<button class="light" data-act="list">+ Добавить</button>':'')+'</div><div>'+
  s.sources.map(a=>'<div class="row chat"><div class="title">'+esc(a.title)+'</div><div class="tools"><button class="switch" role="switch" aria-label="'+esc(a.title)+'" aria-checked="'+a.enabled+'" data-act="switch" data-id="'+esc(a.id)+'"></button>'+(!mini?'<button aria-label="Удалить источник" data-act="remove" data-id="'+esc(a.id)+'">×</button>':'')+'</div></div>').join('')+
  '</div>'+(!count?'<p>Включите источник на компьютере или в списке выше.</p>':'')+'</section>'+
  (mini?'<p>Можно закрыть панель. Поиск выполняет домашний сервер.</p>':'<section><h2>Уведомления</h2><p>'+esc(s.group)+' · '+esc(s.bot?'@'+s.bot:'Бот подключается')+'</p><p>В личном чате с ботом доступны /status, /pause и /resume. После запуска эту вкладку можно закрыть.</p>'+miniMenu(s)+'<details><summary>Обновить токен бота</summary>'+botForm()+'</details></section>');
}
async function paint(s){
  state=s;
  let html=(s.issue?'<div class="warning">'+esc(s.issue)+'</div>':'')+((!mini&&start(s))||dashboard(s));
  if(html!==lastView){
    lastView=html;
    $('content').innerHTML=html;
    revision=0;
    if(qrURL) URL.revokeObjectURL(qrURL);
  }
  if($('code') && revision!==s.qr){
    const blob=await request('qr');
    if($('code')&&blob.size){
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
  $('list').innerHTML=rows.map(d=>'<button class="entry" data-act="add" data-id="'+d.chat_id+'">'+esc(d.title)+'<small>'+(d.kind==='group'?'Группа':'Канал')+'</small></button>').join('')||'<p>Нет доступных чатов. Проверьте подписку и ограничения копирования.</p>';
}
$('query').oninput=filter;
$('close').onclick=()=>$('picker').close();
let generation=0, polling=false, networkError=false;
async function act(action, data){
  if(waiting||expired) return;
  generation++;
  waiting=true;
  notice();
  $('picker').close();
  document.body.classList.add('wait');
  try{
    if(action==='run') await paint(await request('run',{running:!state.running}));
    else if(action==='switch'){
      const a=state.sources.find(s=>s.id===data.id);
      await paint(await request('source',{id:a.id,enabled:!a.enabled}));
    } else {
      if(action==='clearMenu'){
        if(!confirm('Вернуть стандартное меню бота в вашем личном чате?')) return;
        action='menu';data={url:''};
      }else if(action==='menu'&&!confirm('Заменить кнопку меню в вашем личном чате с ботом? Убедитесь, что адрес принадлежит вам.')) return;
      if(action==='remove'&&!confirm('Удалить источник из Sales Flow? Подписка в Telegram сохранится.')) return;
      if(['group','add'].includes(action)) data.id=Number(data.id);
      const result=await request('setup',{action,...data});
      if(action==='list'){
        dialogs=result.dialogs;
        $('query').value='';
        filter();
        $('picker').showModal();
      } else {
        await paint(result);
        if(action==='menu') notice(result.menu?'Кнопка добавлена. Откройте личный чат с ботом.':'Стандартное меню восстановлено.');
      }
    }
  } catch(e){notice(e.message);}
  finally{waiting=false;document.body.classList.remove('wait');}
}
$('content').onsubmit=e=>{
  e.preventDefault();
  const data=Object.fromEntries(new FormData(e.target));
  e.target.reset();
  act(e.target.dataset.act,data);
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
    token=(await request('auth',{value:launch||''})).token;
    launch='';
    await refresh();
    document.addEventListener('visibilitychange',refresh);
    function tick(){
      if(expired) return;
      refresh();
      setTimeout(tick,mini?12000:state?.group?6000:1800);
    }
    setTimeout(tick,1800);
  }catch(e){$('content').replaceChildren();notice(e.message);}
})();
