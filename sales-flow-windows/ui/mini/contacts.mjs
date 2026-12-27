import rules from './rules.mjs';
import {title} from './data.mjs';
const direct=/^(?:@|(?:https?:\/\/)?(?:www\.)?(?:t|telegram)\.me\/)?([a-z][\w]{0,31})\/?(?:[?#][^\s]*)?$/i;
const mention=/(?<![\p{L}\p{N}_.@/])(?:@|(?:https?:\/\/)?(?:www\.)?(?:t|telegram)\.me\/)([a-z][a-z0-9_]{0,31})(?![a-z0-9_]|\/[^\s.,!?])/giu;
const norm=s=>s.trim().toLowerCase().replaceAll('ё','е');
const eligible=id=>!rules.ignore.includes(id)&&!id.endsWith('bot');
export const username=q=>direct.exec(q.trim())?.[1].toLowerCase()||'';
export const byName=q=>/^@|^(?:https?:\/\/)?(?:www\.)?(?:telegram|t)\.me\//i.test(q.trim());
// Pull all explicit mentions. A channel message URL is not a contact.
const cache=new WeakMap();
export function contacts(e){
  if(cache.has(e))return cache.get(e);
  const names=new Set();
  for(const [,value] of e.text.matchAll(mention)){
    const id=value.toLowerCase();
    if(eligible(id))names.add(id);
  }
  const id=username(e.analysis?.contact||'');
  if(id&&eligible(id)&&!new RegExp('(?:t|telegram)\\.me/'+id+'/[^\\s.,!?]','i').test(e.text))names.add(id);
  const list=[...names];
  cache.set(e,list);
  return list;
}
export function lookup(rows,q,sources){
  const needle=norm(q);
  if(!needle)return rows;
  const key=username(needle),only=byName(needle);
  const exact=[],prefix=[],other=[];
  for(const e of rows){
    const users=contacts(e);
    if(key&&users.includes(key))exact.push(e);
    else if(key&&users.some(id=>id.startsWith(key)))prefix.push(e);
    else if(only){
      if(needle==='@'&&users.length)other.push(e);
    }else if(norm([title(e),e.source||sources[e.src],e.text,...(e.analysis?.tags||[]),...users].join(' ')).includes(needle))other.push(e);
  }
  return exact.length&&only?exact:exact.concat(prefix,other);
}
