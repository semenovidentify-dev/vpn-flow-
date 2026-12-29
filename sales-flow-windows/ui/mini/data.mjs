import rules from './rules.mjs';
export const periods=['Сегодня','Вчера','7 дней','Всё время'];
export const states={order:'Заявка',duplicate:'Дубль',rejected:'Отсеяно'};
export const title=e=>e.title||e.analysis?.tags[0]||'Заявка';

export function decode(row){
  const tags=row.services.map(k=>rules.labels[k]).filter(t=>typeof t==='string');
  return {...row,title:tags[0]||row.text.split('\n')[0].slice(0,68)||'Заявка',
    analysis:{tags,budget:row.budget,contact:row.contact,ambiguous:row.ambiguous,why:row.why}};
}

export class Windows {
  constructor(call=globalThis.fetch.bind(globalThis)){this.call=call;this.token=''}
  async request(path,body){
    const binary=body instanceof Blob;
    const headers={'Content-Type':binary?'application/octet-stream':'application/json'};
    if(this.token)headers.Authorization='Bearer '+this.token;
    const c=new AbortController(),timer=setTimeout(()=>c.abort(),binary||body?.action==='finish'?60000:15000);
    try{
      const response=await this.call('/api/'+path,{method:body?'POST':'GET',body:binary?body:body?JSON.stringify(body):undefined,headers,cache:'no-store',credentials:'omit',redirect:'error',signal:c.signal});
      if(response.status===401){this.token='';throw Error('Заново откройте Sales Flow из меню бота.')}
      if(!response.ok){
        const err=new Error(response.status===409?'Запись изменилась на другом устройстве.':'Сервер не смог выполнить действие.');
        if(response.status===400 && ['membership','outbox','works','source','run'].includes(path.split('/')[0])){
          const data=await response.json();
          if(typeof data.error==='string')err.message=data.error;
        }
        err.status=response.status;throw err;
      }
      if(body?.action==='image'&&path==='works'){
        if(response.headers.get('content-type')!=='image/jpeg')throw Error('Файл недоступен.');
        return await response.blob();
      }
      return await response.json();
    } finally {clearTimeout(timer)}
  }
  async authorize(initData){
    if(!initData)throw Error('Откройте панель из меню бота.');
    this.token=(await this.request('auth',{value:initData})).token;
    if(!this.token)throw Error('Вход не подтверждён.');
    this.until=Date.now()+900000;
  }
  async start(initData){
    await this.authorize(initData);
    return this.state();
  }
  async snapshot(path='state',body){
    const v=await this.request(path,body);
    if(!Array.isArray(v.sources))throw Error('Сервер не прислал состояние поиска.');
    return v;
  }
  adopt(v){
    this.raw=v;
    return {running:v.running,enabled:v.sources.map(x=>x.enabled),events:[]};
  }
  async state(path='state',body){
    return this.adopt(await this.snapshot(path,body));
  }
  async dashboard(period){
    const v=await this.request('dashboard',{period});
    return {...v,recent:v.recent.map(decode)};
  }
  async page(path,body){
    const result=await this.request(path,body);
    if(!Array.isArray(result.items)||!Number.isSafeInteger(result.before))throw Error('Список заявок недоступен');
    return {before:result.before,items:result.items.map(decode)};
  }
  orders(before=0,contact=''){return this.page('orders',{before,contact})}
  change(op,id,draftGuard){
    if(op==='run')return this.state('run',{running:!this.raw.running,previous:this.raw.running,draftGuard});
    const src=this.raw.sources[id];return this.state('source',{id:src.id,enabled:!src.enabled,previous:src.enabled,draftGuard});
  }
  async mark(e,key){
    const field=key==='reply'?'replied':key==='star'?'star':'rating';
    const value=field==='rating'?(e.rating===key?null:key):!e[field];
    return decode(await this.request('mark',{id:e.id,version:e.version,field,value}));
  }
}
