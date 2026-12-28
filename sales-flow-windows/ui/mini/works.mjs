import * as view from './workview.mjs';
import {esc} from './ui.mjs';

const $=id=>document.getElementById('pf-'+id);
const sheet=document.getElementById('sheet');
const nonce=()=>Array.from(crypto.getRandomValues(new Uint8Array(16)),b=>b.toString(16).padStart(2,'0')).join('');
const ref=x=>({id:x.id,file:x.file,rev:x.rev});
export function portfolio(provider,show,back,endSession){
  let list,w,job,active,viewer,lead,picks,operation,editing=false,session=0;
  const {call,hint}=view;
  const api=(action,d={})=>provider.request('works',{action,...d});
  // Blobs stay only in this open sheet. Full previews are always authorized afresh.
  const urls=new Map(),thumbs=new Map(),waiting=[];
  let fetching=0,original='',listPos=0,listSearch='',pickPos=0,pickSearch='';
  async function pixels(img){
    const id=img.dataset.pixel,page=Number(img.dataset.pg);
    const cached=!page&&thumbs.get(id);
    if(cached)return cached;
    if(fetching>=4)await new Promise(resolve=>waiting.push(resolve));
    fetching++;
    try{
      if(!img.isConnected||!provider.token||!sheet.open)return;
      if(!page&&thumbs.has(id))return await thumbs.get(id);
      const request=api('image',{id,page});
      if(!page){
        if(thumbs.size>=36)thumbs.delete(thumbs.keys().next().value);
        thumbs.set(id,request);
      }
      try{return await request}
      catch(e){if(thumbs.get(id)===request)thumbs.delete(id);throw e}
    }finally{fetching--;waiting.shift()?.()}
  }
  const fail=e=>{
    if(!provider.token)return endSession();
    const message=e.status===409?'Запись изменилась на другом устройстве. Вернитесь и обновите список.':
      e.name==='AbortError'||e instanceof TypeError?
        (operation?'Сервер не подтвердил действие. Проверьте сеть и повторите без изменений.':'Связь прервалась. Проверьте сеть и повторите.'):e.message;
    const target=document.getElementById('sf-error');
    if(target){
      target.textContent=message;
      if(target.nextElementSibling?.classList.contains('pf-actions'))sheet.scrollTop=sheet.scrollHeight;
      else target.scrollIntoView({block:'center'});
    }
  };
  function clearImages(){
    for(const src of urls.values())URL.revokeObjectURL(src);
    urls.clear();
    observer.disconnect();
  }
  const observer=new IntersectionObserver(events=>events.forEach(async({target:img,isIntersecting})=>{
    if(!isIntersecting||!img.isConnected)return;
    observer.unobserve(img);
    try{
      const data=await pixels(img);
      if(!data||!img.isConnected||!provider.token||!sheet.open)return;
      const src=URL.createObjectURL(data);urls.set(img,src);img.src=src;
      img.parentElement.classList.add('pf-ready');
    }catch(e){
      if(!provider.token)return endSession();
      if(img.isConnected){
        const retry=document.createElement('span');
        retry.className='pf-again';retry.textContent='Повторить';
        retry.setAttribute('role','button');retry.tabIndex=0;
        retry.onkeydown=ev=>{if(ev.key==='Enter'||ev.key===' '){ev.preventDefault();retry.click()}};
        retry.onclick=ev=>{ev.stopPropagation();retry.remove();observer.observe(img)};
        img.parentElement.append(retry);
      }
    }
  }),{rootMargin:'140px'});
  function hydrate(){
    clearImages();
    sheet.querySelectorAll('img[data-pixel]').forEach(img=>observer.observe(img));
    if($('find'))$('find').oninput=()=>{
      const q=$('find').value.trim().toLowerCase().replaceAll('ё','е');
      let n=0;
      sheet.querySelectorAll('[data-filter]').forEach(el=>{
        el.hidden=!el.dataset.filter.toLowerCase().replaceAll('ё','е').includes(q);
        if(!el.hidden)n++;
      });
      $('none').hidden=!!n;
    };
  }
  function stop(){
    session++;active=null;job=null;viewer=null;editing=false;operation=null;
    clearImages();thumbs.clear();
    listPos=pickPos=0;listSearch=pickSearch=original='';
    list=w=lead=picks=null;
  }
  sheet.addEventListener('close',()=>{if(!sheet.open)stop()});
  const project=id=>list.items.find(x=>x.id===id);
  function restoreSearch(search,pos){
    if($('find')){$('find').value=search;$('find').oninput()}
    sheet.scrollTop=pos;
  }
  function paintList(){
    editing=false;job=null;operation=null;
    show('Работы',view.catalog(list));restoreSearch(listSearch,listPos);
  }
  async function load(){
    const n=session;
    const data=await api('list');
    if(session!==n||!provider.token)return false;
    list=data;return true;
  }
  function details(id){
    editing=false;operation=null;job=null;w=project(id);
    if(!w)return paintList();
    show('Работа',view.details(w));
  }
  function collect(){
    if(!$('form'))return;
    for(const k of ['title','description','link','category'])w[k]=$(k).value;
    w.tags=$('tags').value.split(',').map(t=>t.trim()).filter(Boolean);
    w.enabled=$('enabled').checked;
  }
  function grid(){
    if(!$('files'))return;
    $('files').innerHTML=view.files(w);
    $('count').textContent=w.files.length?'Файлы · '+w.files.length+' из 8':'До 8 файлов';
    hydrate();
  }
  function dirty(){
    if(!$('form'))return false;
    collect();
    return !!job||JSON.stringify(w)!==original;
  }
  function warn(){
    const n=$('warning');
    if(!n)return;
    n.hidden=false;n.scrollIntoView({block:'nearest'});
    n.querySelector('button').focus({preventScroll:true});
  }
  sheet.addEventListener('sf-back',e=>{
    if(!provider.token)return;
    if(sheet.querySelector('[data-act=sf-w-return]')){
      e.preventDefault();handle('return');
    }else if($('form')&&(active||dirty())){
      e.preventDefault();
      if(!active)warn();
    }
  });
  function edit(initial=false){
    if(initial){w={...w,files:w.files.slice(),tags:w.tags.slice()};operation=null}
    if(initial)original=JSON.stringify(w);
    editing=true;
    show(w.id?'Редактировать':'Добавить работу',view.fields(w));grid();
    $('form').onsubmit=e=>{e.preventDefault()};
    $('input').onchange=()=>{
      const selected=Array.from($('input').files);
      $('input').value='';
      if(!selected.length)return;
      if(w.files.length+selected.length>8)return fail(Error('В одном проекте может быть до 8 файлов.'));
      const types=['image/jpeg','image/webp','image/png','application/pdf'];
      if(selected.some(f=>!types.includes(f.type)||!f.size||f.size>12*1024*1024)){
        return fail(Error('Выберите JPG, PNG, WebP или PDF до 12 МБ. Для HEIC сначала сохраните копию в JPEG.'));
      }
      document.getElementById('sf-error').textContent='';
      $('warning').hidden=true;
      job={base:w.files.slice(),cover:w.cover,tasks:selected.map(file=>({file,offset:0}))};
      upload(job);
    };
  }
  function disable(value){
    sheet.querySelectorAll('#pf-form button:not(#pf-upload button,#pf-warning button)').forEach(b=>b.disabled=value);
    if($('input'))$('input').disabled=value;
  }
  async function upload(j){
    if(!j||j.busy)return;
    const current=()=>j===job&&!!$('upload')&&provider.token;
    j.busy=true;disable(true);
    const tasks=j.tasks,total=tasks.reduce((n,t)=>n+t.file.size,0);
    function progress(){
      if(!current())return;
      const settled=tasks.filter(t=>t.meta||t.failed).length;
      const bytes=tasks.reduce((n,t)=>n+(t.meta?t.file.size:t.offset*.94),0);
      const pct=Math.min(99,Math.round(bytes*100/total));
      const title=tasks.every(t=>t.failed||t.offset===t.file.size)?'Готовим предпросмотр':
        'Загружаем · '+Math.min(tasks.length,settled+1)+' из '+tasks.length;
      $('upload').innerHTML='<div class="pf-summary"><b>'+title+'</b><span>'+pct+'%</span></div>'+
        '<progress aria-label="Загрузка файлов" value="'+pct+'" max="100"></progress>'+call('cancel','Отменить загрузку','','pf-clear');
    }
    function refresh(){
      if(!current())return;
      w.files=[...j.base,...tasks.filter(t=>t.meta).map(t=>t.meta)];
      w.cover=j.cover||w.files[0]?.id||'';
      grid();disable(true);
    }
    async function send(t){
      const file=t.file;
      try{
        if(!t.ticket)t.ticket=await api('begin',{mime:file.type,size:file.size});
        while(t.offset<file.size&&current()){
          const part=file.slice(t.offset,t.offset+t.ticket.part);
          const reply=await provider.request('works/part?id='+t.ticket.id+'&at='+t.offset,part);
          if(reply.offset!==t.offset+part.size)throw Error('Повторите загрузку.');
          t.offset=reply.offset;
          progress();
        }
        if(!current())return;
        const meta=await api('finish',{id:t.ticket.id});
        if(!current())return;
        if(w.files.some(f=>f.id===meta.id))t.failed='Такой файл уже добавлен.';
        else {t.meta=meta;refresh()}
      }catch(e){
        if(!provider.token)return endSession();
        if(e.status===400||e.status===413)t.failed=e.status===413?'Файл превышает лимит сервера.':e.message;
        else t.pending=true;
      }
    }
    try{
      const queue=tasks.filter(t=>!t.meta&&!t.failed);
      queue.forEach(t=>t.pending=false);
      progress();
      async function lane(){
        while(current()&&queue.length&&!tasks.some(t=>t.pending))await send(queue.shift());
      }
      await Promise.all([lane(),lane()]);
      if(!current())return;
      const retry=tasks.some(t=>t.pending);
      const errors=tasks.filter(t=>t.failed).map(t=>esc(t.file.name)+' — '+esc(t.failed));
      if(retry)errors.push('Нет связи с сервером. Продолжите с последней загруженной части.');
      if(errors.length){
        $('upload').innerHTML='<p class="error" role="alert">'+errors.join('<br>')+'</p>'+
          (retry?call('retry','Продолжить загрузку'):'')+call('cancel',w.files.length?'Оставить загруженные':'Понятно');
      }else{
        job=null;disable(false);
        $('upload').innerHTML=hint('Файлы готовы. Сохраните работу, чтобы добавить их в библиотеку.');
      }
    }finally{j.busy=false}
  }
  function viewFile(file,origin,page=1){
    viewer={file,origin,page};
    show(file.mime==='application/pdf'?'Документ':'Изображение',view.viewer(file,page));
  }
  function choose(){
    if($('find')){pickPos=sheet.scrollTop;pickSearch=$('find').value}
    show('Работы к отклику',view.choose(list,picks));
    if($('find')){
      $('find').value=pickSearch;$('find').oninput();
      sheet.querySelectorAll('[data-project]').forEach(el=>el.onchange=()=>{
        picks.find(p=>p.id===el.dataset.project).file=el.value;
        el.nextElementSibling.textContent=el.value==='link'?'Ссылка':'Просмотр';
      });
    }
    sheet.scrollTop=pickPos;
  }
  function command(data){
    const body=JSON.stringify(data);
    if(operation?.body!==body)operation={body,op:nonce()};
    return provider.request('works',{...data,op:operation.op});
  }
  async function handle(act,id,items){
    if(!provider.token)return;
    if(act==='cancel'&&$('upload')){
      job=null;disable(false);$('upload').innerHTML='';return;
    }
    if(active)return;
    if((act==='open'||act==='new')&&$('find')){
      listSearch=$('find').value;listPos=sheet.scrollTop;
    }
    const guard={};active=guard;
    const error=document.getElementById('sf-error');
    if(error)error.textContent='';
    try{
      if(act==='list'){
        show('Работы',hint('Загружаем портфолио…'));
        if(await load())paintList();
      }else if(act==='new'){
        w={id:'',rev:0,title:'',tags:[],description:'',category:'',files:[],cover:'',link:'',enabled:true};
        edit(true);
      }else if(act==='open')details(id);
      else if(act==='edit')edit(true);
      else if(act==='browse'&&!job)$('input').click();
      else if(act==='retry')upload(job);
      else if(act==='stay')$('warning').hidden=true;
      else if(act==='remove'){
        w.files=w.files.filter(x=>x.id!==id);
        if(w.cover===id)w.cover=w.files[0]?.id||'';
        grid();
      }else if(act==='cover'){w.cover=id;grid()}
      else if(act==='discard'&&dirty())warn();
      else if(act==='discard'||act==='leave'){
        job=null;
        if(w.id)details(w.id);else paintList();
      }
      else if(act==='save'){
        if(job||!$('form').reportValidity())return;
        collect();
        $('warning').hidden=true;
        if(!w.files.length&&!w.link.trim())return fail(Error('Выберите файл или добавьте ссылку на кейс.'));
        if(w.tags.length>20||w.tags.some(t=>t.length>36))return fail(Error('Укажите до 20 тегов по 36 символов.'));
        const b=sheet.querySelector('[data-act=sf-w-save]');
        const controls=[...$('form').elements].filter(el=>!el.disabled);
        controls.forEach(el=>el.disabled=true);b.textContent='Сохраняем…';
        try{
          const {id,rev,title,description,category,tags,link,cover,enabled}=w;
          const reply=await command({action:'save',id,rev,title,description,category,tags,link,cover,enabled,
                                       files:w.files.map(f=>f.id)});
          if(active===guard&&await load())details(reply.id);
        }finally{controls.forEach(el=>el.disabled=false);b.textContent='Сохранить работу'}
      }else if(act==='delete'){
        show('Удалить работу?',hint('«'+w.title+'» и её файлы будут удалены из библиотеки. В затронутых откликах придётся заново подтвердить отправку.')+
          call('destroy','Удалить',id,'wide pf-delete')+call('open','Оставить',id));
      }else if(act==='destroy'){
        await command({action:'delete',id:w.id,rev:w.rev});
        thumbs.clear();if(active===guard&&await load())paintList();
      }else if(act==='view'||act==='editview'){
        if(editing)collect();
        viewFile(w.files.find(x=>x.id===id),act);
      }else if(act==='next'||act==='prev'){
        viewFile(viewer.file,viewer.origin,viewer.page+(act==='next'?1:-1));
      }else if(act==='return'){
        if(viewer.origin==='editview')edit();
        else if(viewer.origin==='picker')choose();
        else details(w.id);
      }else if(act==='pick'){
        lead=items.find(r=>r.id===Number(id));
        if(!await load())return;
        const media=lead.review.allowedMedia||['photo','pdf','link'];
        list={...list,items:list.items.map(item=>{
          const files=item.files.filter(f=>media.includes(f.mime==='application/pdf'?'pdf':'photo'));
          const link=media.includes('link')?item.link:'';
          const cover=files.some(f=>f.id===item.cover)?item.cover:files[0]?.id||'';
          return {...item,files,link,cover};
        }).filter(item=>item.files.length||item.link)};
        picks=(lead.review.works||[]).map(ref).filter(x=>project(x.id)?.rev===x.rev);
        sheet.scrollTop=pickPos=0;pickSearch='';choose();
      }else if(act==='toggle'){
        if(picks.some(x=>x.id===id))picks=picks.filter(x=>x.id!==id);
        else{
          if(picks.length>=3)throw Error('Сначала уберите один из трёх проектов.');
          const x=project(id);
          picks.push({id,rev:x.rev,file:x.cover||'link'});
        }
        choose();
      }else if(act==='inspect'){
        const key=picks.find(x=>x.id===id).file;
        if(key==='link'){
          viewer={origin:'picker'};
          show('Ссылка на кейс','<div class="sf-copy">'+esc(project(id).link)+'</div>'+call('return','Готово'));
        }else viewFile(project(id).files.find(x=>x.id===key),'picker');
      }else if(act==='clear'){picks=[];choose()}
      else if(act==='apply'){
        const result=await provider.request('outbox',{action:'select',id:lead.id,pickRev:lead.review.pickRev||0,works:picks});
        if(active===guard)back(result);
      }else if(act==='closepick'){
        const result=await provider.request('outbox',{action:'info',id:lead.id});
        if(active===guard)back(result);
      }
    }catch(e){
      if(active===guard){
        if(!document.getElementById('sf-error')||act==='list')show('Работы',call('list','Повторить'));
        fail(e);
      }
    }finally{if(active===guard)active=null}
  }
  return {hydrate,handle};
}
