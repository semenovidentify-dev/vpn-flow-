import rules from './rules.mjs';
import {esc,ico,btn,plural} from './ui.mjs';

export const labels=rules.labels;
export const call=(act,label,id='',cls='wide secondary',attrs='')=>btn('sf-w-'+act,label,cls,id,attrs);
export const hint=t=>'<p class="hint">'+esc(t)+'</p>';
export const fileName=f=>f.mime==='application/pdf'?'PDF · '+plural(f.pages,['страница','страницы','страниц']):'Изображение';
export const size=n=>n>=1048576?(n/1048576).toFixed(1).replace('.',',')+' МБ':Math.ceil(n/1024)+' КБ';
export const picture=(key,page=0,label='Обложка')=>key?
  '<span class="pf-photo"><img loading="lazy" data-pixel="'+esc(key)+'" data-pg="'+page+'" alt="'+esc(label)+'"></span>':
  '<span class="pf-photo pf-url">'+ico('layers')+'<span>Ссылка</span></span>';
const tags=w=>w.tags.map(t=>'<span>'+esc(t)+'</span>').join('');
const category=w=>esc(labels[w.category]);
const filter=()=>'<input type="search" id="pf-find" autocomplete="off" placeholder="Название, категория или тег" aria-label="Найти работу">';
const row=w=>'<span class="pf-text"><b>'+esc(w.title)+'</b><small>'+category(w)+'</small></span>';
const data=w=>'data-filter="'+esc([w.title,w.description,labels[w.category],...w.tags].join(' '))+'"';
const nothing='<p id="pf-none" class="hint" hidden>Ничего не найдено. Попробуйте другое слово.</p>';
export function catalog(list){
  const n=list.items.length;
  const add=call('new',ico('plus')+'Добавить работу','','wide primary');
  if(!n)return '<div class="pf-empty"><span>'+ico('layers')+'</span><h3>Портфолио пока пусто</h3>'+
    hint('Добавьте примеры с телефона. Sales Flow предложит подходящие работы в черновике отклика.')+'</div>'+add+
    '<div class="pf-privacy">Только для владельца · Без публикации на сайте</div>';
  return '<div class="pf-summary"><strong>'+plural(n,['проект','проекта','проектов'])+'</strong><span>На сервере · '+size(list.used)+'</span></div>'+
    add+filter()+'<div class="pf-grid">'+list.items.map(w=>call('open',picture(w.cover)+
    '<span class="pf-tile-meta"><small>'+category(w)+'</small><b>'+esc(w.title)+'</b><span>'+
    (w.enabled?(w.files.length?plural(w.files.length,['файл','файла','файлов']):'Кейс по ссылке'):'Скрыто из подбора')+
    '</span></span>',w.id,'pf-tile',data(w))).join('')+'</div>'+nothing;
}
export function details(w){
  return (w.cover?call('view',picture(w.cover,1,w.title),w.cover,'pf-hero','aria-label="Посмотреть обложку"'):'')+
    '<div class="pf-summary"><small>'+category(w)+'</small><span>'+(w.enabled?'В подборе':'Скрыто из подбора')+'</span></div>'+
    '<h3>'+esc(w.title)+'</h3>'+(w.description?'<p class="pf-desc">'+esc(w.description)+'</p>':'')+
    '<div class="pf-tags">'+tags(w)+'</div>'+w.files.map((f,i)=>call('view',picture(f.id)+
    '<span class="pf-text"><b>'+fileName(f)+'</b><small>'+size(f.size)+(f.id===w.cover?' · Обложка':'')+'</small></span>'+
    ico('right'),f.id,'pf-row')).join('')+
    (w.link?'<a class="pf-link" target="_blank" rel="noopener noreferrer" href="'+esc(w.link)+'">'+esc(w.link)+'</a>':'')+
    call('edit','Редактировать',w.id,'wide primary')+call('list','Все работы')+call('delete','Удалить работу',w.id,'wide pf-danger');
}
export function fields(w){
  const field=(id,label,v,max,ph,attrs='')=>'<label class="sf-field">'+label+
    '<input id="pf-'+id+'" value="'+esc(v)+'" maxlength="'+max+'" placeholder="'+esc(ph)+'" '+attrs+'></label>';
  return '<form id="pf-form" autocomplete="off"><div id="pf-warning" role="alert" hidden><b>Выйти без сохранения?</b>'+
    hint('Несохранённые изменения и незавершённые загрузки будут потеряны.')+
    call('stay','Продолжить редактирование','','wide primary')+call('leave','Выйти без сохранения','','wide pf-danger')+'</div><div class="pf-drop">'+
    call('browse',ico('plus')+'Выбрать файлы','','pf-choose')+
    '<small>JPG, PNG, WebP и PDF · до 12 МБ каждый<br><span id="pf-count">До 8 файлов</span> · до 16 страниц в PDF</small>'+
    '<input hidden type="file" id="pf-input" multiple accept="image/jpeg,image/png,image/webp,application/pdf"></div>'+
    '<div id="pf-upload" aria-live="polite"></div><div id="pf-files"></div>'+
    field('title','Название',w.title,90,'Например, сайт студии','required')+
    '<label class="sf-field">Категория<select id="pf-category" required><option value="">Выберите направление</option>'+
    Object.entries(labels).map(([v,n])=>'<option value="'+v+'" '+(w.category===v?'selected':'')+'>'+esc(n)+'</option>').join('')+
    '</select></label>'+field('tags','Теги через запятую · до 20',w.tags.join(', '),740,'Tilda, лендинг, бронирование')+
    '<label class="sf-field">Описание<textarea id="pf-description" rows="3" maxlength="700" placeholder="Какая задача была у клиента и что вы сделали">'+esc(w.description)+'</textarea></label>'+
    field('link','Ссылка на кейс · HTTPS',w.link,350,'https://…','type="url" inputmode="url"')+
    '<label class="sf-tick"><input type="checkbox" id="pf-enabled" '+(w.enabled?'checked':'')+'>Предлагать в откликах</label>'+
    hint('По умолчанию в отклик попадает обложка или ссылка, если файлов нет. Перед отправкой можно выбрать другой материал.')+
    '<div class="pf-actions pf-save">'+call('discard','Отмена','','pf-clear')+call('save','Сохранить работу','','wide primary')+'</div></form>';
}
export function files(w){
  return w.files.map(f=>'<div class="pf-row">'+call('editview',picture(f.id),f.id,'pf-icon','aria-label="Посмотреть файл"')+
    '<div class="pf-text"><b>'+fileName(f)+'</b><small>'+size(f.size)+'</small>'+
    call('cover',w.cover===f.id?ico('check')+'Обложка':'Сделать обложкой',f.id,'pf-cover','aria-pressed="'+(w.cover===f.id)+'"')+
    '</div>'+call('remove',ico('close'),f.id,'pf-x','aria-label="Убрать файл"')+'</div>').join('');
}
export function viewer(file,page){
  const control=file.pages>1?'<div class="pf-pager">'+call('prev',ico('back'),'','pf-x','aria-label="Назад" '+(page===1?'disabled':''))+
      '<span>Страница '+page+' из '+file.pages+'</span>'+call('next',ico('right'),'','pf-x','aria-label="Далее" '+(page===file.pages?'disabled':''))+'</div>':'';
  return '<div class="pf-zoom">'+picture(file.id,page,'Предпросмотр')+'</div>'+control+call('return','Готово','','wide primary');
}
export function caption(r){
  let message=r.draft;
  for(const w of r.works||[]){
    const link=w.link||(r.caseLinks!==false&&w.caseLink);
    if(link&&!message.split(/\s+/).includes(link))message+='\n'+link;
  }
  return message;
}
export function picked(r,id,editable){
  const works=r.works||[];
  const docs=works.some(p=>p.pdf);
  const media=r.allowedMedia||['photo','pdf','link'];
  const formats=media.map(k=>({photo:'изображения',pdf:'PDF',link:'ссылки'})[k]).join(', ');
  return '<div class="pf-picks"><b>Работы'+(works.length?' · '+works.length:'')+'</b>'+
    works.map(p=>'<div class="pf-row">'+picture(p.file==='link'?p.cover:p.file)+
      '<span class="pf-text"><b>'+esc(p.title)+'</b><small>'+(p.link?'Ссылка':p.pdf?'PDF':docs?'JPG как файл':'Фото')+
      (p.caseLink&&r.caseLinks!==false?' + ссылка':'')+(p.why?' · '+esc(p.why):'')+'</small></span></div>').join('')+
    (media.length<3?hint(media.length?'Подходят только '+formats+'.':'По условиям заказа оставьте отклик без портфолио.'):'')+
    (!works.length&&media.length?hint(r.pickRev?'Отклик без вложений.':'Подходящих работ пока нет.'):'')+
    (editable&&media.length?call('pick',works.length?'Изменить подборку':'Добавить из работ',id):'')+'</div>';
}
export function choose(list,picks){
  const items=list.items.filter(w=>w.enabled);
  if(!items.length)return hint('Нет доступных работ для этого формата. Проверьте материалы и разрешение на подбор.')+call('list','Открыть работы')+call('closepick','К отклику');
  return '<div class="pf-summary"><b>Выбрано '+picks.length+' из 3</b>'+call('clear','Убрать все','','pf-clear')+'</div>'+
    hint('Выберите один файл или ссылку на каждый проект. Чтобы заменить работу, снимите с неё отметку.')+filter()+
    items.map(w=>{
      const pick=picks.find(x=>x.id===w.id);
      const opts=[...w.files.map((f,i)=>[f.id,(i+1)+'. '+fileName(f)+(f.id===w.cover?' · Обложка':'')]),...(w.link?[['link','Ссылка на кейс']]:[])];
      return '<div class="pf-option" '+data(w)+'>'+call('toggle',picture(w.cover)+row(w)+
        '<span class="pf-check">'+(pick?ico('check'):'')+'</span>',w.id,'pf-row','aria-pressed="'+!!pick+'"')+
        (pick?'<div class="pf-which"><select data-project="'+w.id+'" aria-label="Материал для отклика">'+
          opts.map(([v,label])=>'<option value="'+v+'" '+(pick.file===v?'selected':'')+'>'+esc(label)+'</option>').join('')+'</select>'+
          call('inspect',pick.file==='link'?'Ссылка':'Просмотр',w.id,'pf-clear')+'</div>':'')+'</div>';
    }).join('')+nothing+'<div class="pf-actions">'+call('apply','Готово · '+picks.length,'','wide primary')+call('closepick','Назад')+'</div>';
}

