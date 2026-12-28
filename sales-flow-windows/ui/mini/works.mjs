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
  const urls=new Map();
  const fail=e=>{
    if(!provider.token)return endSession();
    const message=e.status===409?'Запись изменилась на другом устройстве. Вернитесь и обновите список.':
      e.name==='AbortError'||e instanceof TypeError?'Связь прервалась. Проверьте сеть и повторите.':e.message;
    const target=document.getElementById('sf-error');
    if(target){target.textContent=message;target.scrollIntoView({block:'nearest'})}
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
      const data=await api('image',{id:img.dataset.pixel,page:Number(img.dataset.pg)});
      if(!img.isConnected||!provider.token)return;
      const src=URL.createObjectURL(data);urls.set(img,src);img.src=src;
      img.parentElement.classList.add('pf-ready');
    }catch(e){
      if(!provider.token)return endSession();
      if(img.isConnected){
        const retry=document.createElement('span');
        retry.className='pf-again';retry.textContent='Повторить';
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
    clearImages();
    list=w=lead=picks=null;
  }
  sheet.addEventListener('close',()=>{if(!sheet.open)stop()});
  const project=id=>list.items.find(x=>x.id===id);
  function paintList(){
    editing=false;job=null;operation=null;
    show('Работы',view.catalog(list));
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
    hydrate();
  }
  function edit(initial=false){
    if(initial){w={...w,files:w.files.slice(),tags:w.tags.slice()};operation=null}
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
      job={files:selected,index:0,offset:0};
      upload(job);
    };
  }
  function disable(value){
    sheet.querySelectorAll('#pf-form button:not(#pf-upload button)').forEach(b=>b.disabled=value);
    if($('input'))$('input').disabled=value;
  }
  async function upload(j){
    if(!j||j.busy)return;
    const current=()=>j===job&&!!$('upload')&&provider.token;
    j.busy=true;disable(true);
    function progress(title){
      if(!current())return;
      const pct=Math.round((j.index+j.offset/j.files[j.index].size)*100/j.files.length);
      $('upload').innerHTML='<div class="pf-summary"><b>'+esc(title)+'</b><span>'+pct+'%</span></div>'+
        '<progress value="'+pct+'" max="100"></progress>'+call('cancel','Отменить загрузку','','pf-clear');
    }
    try{
      while(j.index<j.files.length&&current()){
        const file=j.files[j.index];
        progress('Файл '+(j.index+1)+' из '+j.files.length);
        if(!j.ticket)j.ticket=await api('begin',{mime:file.type,size:file.size});
        while(j.offset<file.size&&current()){
          const part=file.slice(j.offset,j.offset+j.ticket.part);
          const reply=await provider.request('works/part?id='+j.ticket.id+'&at='+j.offset,part);
          if(reply.offset!==j.offset+part.size)throw Error('Повторите загрузку.');
          j.offset=reply.offset;
          progress('Файл '+(j.index+1)+' из '+j.files.length);
        }
        if(!current())return;
        progress('Готовим предпросмотр');
        const meta=await api('finish',{id:j.ticket.id});
        if(!current())return;
        if(w.files.some(f=>f.id===meta.id))throw Error('Такой файл уже добавлен.');
        w.files.push(meta);
        if(!w.cover)w.cover=meta.id;
        j.ticket=null;j.offset=0;j.index++;
        grid();disable(true);
      }
      if(current()){
        job=null;disable(false);
        $('upload').innerHTML=hint('Файлы готовы. Сохраните работу, чтобы добавить их в библиотеку.');
      }
    }catch(e){
      if(!provider.token)return endSession();
      if(!current())return;
      const message=e.name==='AbortError'||e instanceof TypeError?'Нет связи. Продолжите с последней загруженной части.':e.message;
      $('upload').innerHTML='<p class="error" role="alert">'+esc(message)+'</p>'+
        (e.status===400?'':call('retry','Продолжить загрузку'))+call('cancel','Убрать незагруженные');
    }finally{j.busy=false}
  }
  function viewFile(file,origin,page=1){
    viewer={file,origin,page};
    show(file.mime==='application/pdf'?'Документ':'Изображение',view.viewer(file,page));
  }
  function choose(){
    const position=sheet.scrollTop,search=$('find')?.value||'';
    show('Работы к отклику',view.choose(list,picks));
    if($('find')){
      $('find').value=search;$('find').oninput();
      sheet.querySelectorAll('[data-project]').forEach(el=>el.onchange=()=>{
        picks.find(p=>p.id===el.dataset.project).file=el.value;
      });
    }
    sheet.scrollTop=position;
  }
  function command(data){
    const body=JSON.stringify(data);
    if(operation?.body!==body)operation={body,op:nonce()};
    return provider.request('works',{...data,op:operation.op});
  }
  async function handle(act,id,items){
    if(active||!provider.token)return;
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
      else if(act==='retry')await upload(job);
      else if(act==='cancel'){job=null;disable(false);$('upload').innerHTML=''}
      else if(act==='remove'){
        w.files=w.files.filter(x=>x.id!==id);
        if(w.cover===id)w.cover=w.files[0]?.id||'';
        grid();
      }else if(act==='cover'){w.cover=id;grid()}
      else if(act==='discard'){if(w.id)details(w.id);else paintList()}
      else if(act==='save'){
        if(job||!$('form').reportValidity())return;
        collect();
        const b=sheet.querySelector('[data-act=sf-w-save]');
        b.disabled=true;b.textContent='Сохраняем…';
        try{
          const {id,rev,title,description,category,tags,link,cover,enabled}=w;
          const reply=await command({action:'save',id,rev,title,description,category,tags,link,cover,enabled,
                                       files:w.files.map(f=>f.id)});
          if(active===guard&&await load())details(reply.id);
        }finally{b.disabled=false;b.textContent='Сохранить работу'}
      }else if(act==='delete'){
        show('Удалить работу?',hint('«'+w.title+'» и её файлы будут удалены из библиотеки. В затронутых откликах придётся заново подтвердить отправку.')+
          call('destroy','Удалить',id,'wide pf-delete')+call('open','Оставить',id));
      }else if(act==='destroy'){
        await command({action:'delete',id:w.id,rev:w.rev});
        if(active===guard&&await load())paintList();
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
        sheet.scrollTop=0;choose();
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
