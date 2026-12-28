"""Private, owner-scoped projects. No static URL, remote fetch, site sync or publication."""
from __future__ import annotations

import asyncio
import hashlib
import json
import re
import secrets
import time
import unicodedata
from urllib.parse import urlsplit
from aiohttp import web

from work_media import MB, MAX_FILE, FORMATS, render
from qualify import ORDER, norm
from outbox import PolicyError, atomic, ensure

PART=512*1024
TTL=2*3600
MAX_PROJECTS=300
MAX_TOTAL=3072*MB
SCHEMA="""
CREATE TABLE IF NOT EXISTS sf_works(
 id TEXT PRIMARY KEY, owner INTEGER NOT NULL, rev INTEGER NOT NULL, updated REAL NOT NULL,
 title TEXT NOT NULL, description TEXT NOT NULL, category TEXT NOT NULL, tags TEXT NOT NULL,
 link TEXT NOT NULL, cover TEXT NOT NULL, enabled INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS sf_work_list ON sf_works(owner,updated);
CREATE UNIQUE INDEX IF NOT EXISTS sf_work_url ON sf_works(owner,link) WHERE link!='';
CREATE TABLE IF NOT EXISTS sf_files(
 id TEXT PRIMARY KEY, owner INTEGER NOT NULL, project TEXT NOT NULL, pos INTEGER NOT NULL,
 mime TEXT NOT NULL, size INTEGER NOT NULL, pages INTEGER NOT NULL, digest TEXT NOT NULL,
 original BLOB NOT NULL, safe BLOB NOT NULL, thumb BLOB NOT NULL, cost INTEGER NOT NULL,
 updated REAL NOT NULL, UNIQUE(owner,digest));
CREATE INDEX IF NOT EXISTS sf_work_files ON sf_files(owner,project,pos);
CREATE TABLE IF NOT EXISTS sf_file_pages(
 file TEXT NOT NULL, page INTEGER NOT NULL, pixels BLOB NOT NULL, PRIMARY KEY(file,page));
CREATE TABLE IF NOT EXISTS sf_uploads(
 id TEXT PRIMARY KEY, owner INTEGER NOT NULL, size INTEGER NOT NULL, mime TEXT NOT NULL,
 offset INTEGER NOT NULL, updated REAL NOT NULL);
CREATE TABLE IF NOT EXISTS sf_parts(
 upload TEXT NOT NULL, offset INTEGER NOT NULL, data BLOB NOT NULL, PRIMARY KEY(upload,offset));
CREATE TABLE IF NOT EXISTS sf_work_ops(
 owner INTEGER NOT NULL, op TEXT NOT NULL, fingerprint TEXT NOT NULL, response TEXT NOT NULL,
 updated REAL NOT NULL, PRIMARY KEY(owner,op));
"""
def token(val):
    ensure(isinstance(val,str) and re.fullmatch('[a-f0-9]{32}',val))
    return val


def text(s,limit,lines=False):
    ensure(isinstance(s,str) and len(s)<=limit,'Проверьте длину поля.')
    ensure(all(not unicodedata.category(c).startswith('C') or lines and c=='\n' for c in s),
           'Уберите скрытые символы.')
    return s.strip()


def link(s):
    s=text(s,350)
    if not s:
        return ''
    error='Укажите публичную HTTPS-ссылку на кейс без логина и пароля.'
    try:
        u=urlsplit(s)
        domain=(u.hostname or '').encode('idna').decode('ascii').lower()
        ensure(s.startswith('https://') and u.username is None and u.port in (None,443)
               and re.fullmatch(r'(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{1,61}',domain)
               and not domain.endswith(('.internal','.localhost','.local','.lan','.home'))
               and not re.search(r'[\s\\<>"\x60]|%0[ad]',s,re.I), error)
    except (ValueError,UnicodeError):
        raise PolicyError(error)
    return u._replace(netloc=domain).geturl()


ALIASES={'тильда':'tilda','тильде':'tilda','тильды':'tilda','лендингов':'лендинг',
         'landing':'лендинг','фигма':'figma','фигме':'figma','телеграм':'telegram',
         'битрикс24':'bitrix24','битрикс':'bitrix24','crm':'срм','ии':'ai','1с':'1c',
         'сайтов':'сайт','сайта':'сайт','сайте':'сайт','логотипа':'логотип','лендинга':'лендинг','отеля':'отель','отелю':'отель','отелей':'отель'}
STOP=set('нужно нужны нужен ищем ищу надо проект для про под это как или чтобы есть работа более наш без проекту'.split())


def terms(value):
    out=set()
    for word in re.findall('[a-zа-я0-9]+',norm(value)):
        if len(word)<2 or word in STOP:
            continue
        w=ALIASES.get(word,word)
        for rx,key in ((r'презентаци|слайд','слайды'),(r'инвестор|инвестици|питч','питч'),
                       (r'калькулятор|конфигуратор','расчет'),(r'сверк|сверить','сверка'),
                       (r'прайс','прайс'),(r'коммерческ','кп'),(r'бронир','бронь'),
                       (r'вебхук|webhook','webhook'),(r'заявк','заявка')):
            if re.match(rx,w):
                w=key;break
        if len(w)>=6 and re.fullmatch('[а-я]+',w):
            w=re.sub('(иями|ами|ого|ому|ией|ия|ий|ие|ов|ой|ах|ая|ые|ых|ом|а|у|е|ы|и|я)$','',w)
        out.add(w)
    return out


def formats(body):
    """Use expressed restrictions as a ceiling. Never turn ambiguous media into a link."""
    t=norm(body)
    if re.search(r'(?:без|не присылать|не отправлять)\s+(?:примеров|работ|портфолио|кейсов)|'
                 r'(?:портфолио|примеры|работы)\s+не (?:нуж|отправл|присыл)|только текст',t):
        return []
    choices={'pdf','photo','link'}
    for fmt,pattern in [('link',r'ссыл\w*|url'),('pdf',r'pdf|пдф'),
                        ('photo',r'фото|картин\w*|изображ\w*|jpg|jpeg|png')]:
        if re.search(r'(?:без|не (?:присылать|отправлять|нужны|принимаю))\s+(?:'+pattern+r')\b',t):
            choices.discard(fmt)
        if re.search(r'(?:только|исключительно|портфолио|примеры работ|кейсы|присылайте|отправьте)\s+'
                     r'(?:(?:в виде|в формате|в|как|только)\s+)?(?:'+pattern+r')\b',t):
            choices.intersection_update({fmt})
    if re.search(r'без (?:файлов|вложений)|вложения не (?:принима|нуж)',t):
        choices.intersection_update({'link'})
    return sorted(choices)


def choices(work,allowed):
    result=[f['id'] for f in work['files'] if ('pdf' if f['mime']=='application/pdf' else 'photo') in allowed]
    if work['link'] and 'link' in allowed:
        result.append('link')
    return result


def match_works(items, services, body):
    allowed=formats(body)
    words=terms(body)
    if not services:return []
    if 'расчет' in words and services[0] in ('web','tools'):
        services=[services[0],*([k for k in ('web','tools') if k!=services[0]])]
    elif services[0]=='integration' and ('tilda' in words or 'срм' in words):
        services=['integration','web','automation']
    elif services[0]=='presentation':
        services=['presentation']
    rank=[]
    for w in items:
        if not w['enabled'] or w['category'] not in services:
            continue
        files=choices(w,allowed)
        if not files:
            continue
        selected=w['cover'] if w['cover'] in files else files[0]
        tags=[v for v in w['tags'] if terms(v) and terms(v)<=words]
        hits=terms(w['title']) & words
        detail=terms(w['description']) & words
        if w['category']!=services[0] and not ((terms(w['title']+' '+' '.join(w['tags'])) & words)-{'сайт','tilda','дизайн','проекта','слайды','компани'}):
            continue
        if not tags and not hits and not detail:
            continue
        score=8*len(tags)+4*min(3,len(hits))+min(3,len(detail))+int(services[0]==w['category'])
        specific=words & (terms(w['title'])|terms(' '.join(w['tags']))) & {'расчет','питч','сверка','прайс','бронь','utm','срм','кп','figma','excel','заявка'}
        score+=10*len(specific)
        clue=tags[:2] or sorted(hits or detail)[:2]
        rank.append((score,w['updated'],dict(id=w['id'],rev=w['rev'],file=selected,
                                            why=', '.join(clue))))
    return [v for _,_,v in sorted(rank,key=lambda v:v[:2],reverse=True)[:3]]


class Library:
    def __init__(self,core):
        self.core=core
        self.db=core.db.db
        self.db.executescript(SCHEMA)
        # Only one large decode (including PDFs) at a time. Two total workers.
        self.heavy=asyncio.Lock()
        self.slots=asyncio.Semaphore(2)
        self.expire()

    @property
    def uid(self):
        uid=self.core.s.owner_user_id
        ensure(type(uid) is int and uid>0,'Нужен вход владельца.')
        return uid

    def forget(self,key):
        self.db.execute('DELETE FROM sf_file_pages WHERE file=?',(key,))
        self.db.execute('DELETE FROM sf_files WHERE id=?',(key,))

    def expire(self):
        cutoff=time.time()-TTL
        with atomic(self.db):
            for row in self.db.execute("SELECT id FROM sf_files WHERE project='' AND updated<?",(cutoff,)).fetchall():
                self.forget(row[0])
            self.db.execute('DELETE FROM sf_parts WHERE upload IN (SELECT id FROM sf_uploads WHERE updated<?)',(cutoff,))
            self.db.execute('DELETE FROM sf_uploads WHERE updated<?',(cutoff,))
            self.db.execute('DELETE FROM sf_work_ops WHERE updated<?',(time.time()-7*86400,))

    def quota(self):
        return self.db.execute('SELECT COALESCE(SUM(cost),0) FROM sf_files').fetchone()[0]

    def catalog(self):
        items={}
        for r in self.db.execute('SELECT * FROM sf_works WHERE owner=? ORDER BY updated DESC',(self.uid,)):
            w=dict(r)
            del w['owner']
            w.update(tags=json.loads(w['tags']),enabled=bool(w['enabled']),files=[])
            items[w['id']]=w
        for f in self.db.execute("""SELECT id,project,mime,size,pages FROM sf_files
                             WHERE owner=? AND project<>'' ORDER BY project,pos""",(self.uid,)):
            if f['project'] in items:
                items[f['project']]['files'].append({k:f[k] for k in ('id','mime','size','pages')})
        return items

    def upload(self,key):
        return self.db.execute('SELECT * FROM sf_uploads WHERE id=? AND owner=?',(token(key),self.uid)).fetchone()

    def begin(self,d):
        ensure(set(d)=={'action','size','mime'})
        ensure(type(d['size']) is int and 0<d['size']<=MAX_FILE,'Допустимы файлы до 12 МБ.')
        ensure(isinstance(d['mime'],str) and d['mime'] in FORMATS,'Выберите JPG, PNG, WebP или PDF.')
        self.expire()
        count,pending=self.db.execute('SELECT COUNT(*),COALESCE(SUM(size),0) FROM sf_uploads').fetchone()
        staged=self.db.execute("SELECT COALESCE(SUM(cost),0) FROM sf_files WHERE project=''").fetchone()[0]
        ensure(count<24 and pending+staged+d['size']<=256*MB,'Завершите загрузки или повторите позже.')
        ensure(self.quota()+pending+d['size']<=MAX_TOTAL,'В хранилище мало места.')
        key=secrets.token_hex(16)
        self.db.execute('INSERT INTO sf_uploads VALUES(?,?,?,?,?,?)',
                        (key,self.uid,d['size'],d['mime'],0,time.time()))
        return dict(id=key,part=PART)


    async def part(self,req,check):
        ensure(req.content_type=='application/octet-stream' and req.content_length and
               req.content_length<=PART,'Размер части файла не подходит.')
        key=token(req.query.get('id'))
        at=req.query.get('at','')
        ensure(re.fullmatch(r'[0-9]{1,8}',at))
        offset=int(at)
        ensure(self.upload(key),'Загрузка устарела. Выберите файл заново.')
        async with asyncio.timeout(30):
            data=await req.content.readexactly(req.content_length)
        check()
        u=self.upload(key)
        ensure(u and u['updated']>time.time()-TTL,'Выберите файл заново.')
        ensure(0<=offset<=u['offset'] and offset%PART==0 and
               len(data)==min(PART,u['size']-offset),'Нарушена последовательность загрузки.')
        if offset<u['offset']:
            row=self.db.execute('SELECT data FROM sf_parts WHERE upload=? AND offset=?',(key,offset)).fetchone()
            ensure(row and row[0]==data,'Файл изменился. Выберите его заново.')
        else:
            with atomic(self.db):
                self.db.execute('INSERT INTO sf_parts VALUES(?,?,?)',(key,offset,data))
                self.db.execute('UPDATE sf_uploads SET offset=?,updated=? WHERE id=?',
                                (offset+len(data),time.time(),key))
        return web.json_response(dict(offset=offset+len(data)))

    def drop_upload(self,key):
        self.db.execute('DELETE FROM sf_parts WHERE upload=?',(key,))
        self.db.execute('DELETE FROM sf_uploads WHERE id=?',(key,))

    def file_meta(self,key):
        r=self.db.execute('SELECT id,mime,size,pages FROM sf_files WHERE id=? AND owner=?',
                          (token(key),self.uid)).fetchone()
        return dict(r) if r else None

    async def finish(self,d,check):
        ensure(set(d)=={'action','id'})
        key=token(d['id'])
        upload=self.upload(key)
        if upload and (upload['mime']=='application/pdf' or upload['size']>PART):
            async with self.heavy:
                return await self._decode(key,check)
        return await self._decode(key,check)

    def reused(self,key,digest,mime):
        hit=self.db.execute('SELECT id,project,mime FROM sf_files WHERE owner=? AND digest=?',(self.uid,digest)).fetchone()
        if hit:
            if hit['project'] or hit['mime']!=mime:
                self.drop_upload(key)
                raise PolicyError('Такой файл уже есть в портфолио.' if hit['project'] else 'Содержимое не совпадает с форматом.')
            self.db.execute('UPDATE sf_files SET updated=? WHERE id=?',(time.time(),hit['id']))
            self.drop_upload(key)
            return self.file_meta(hit['id'])

    async def _decode(self,key,check):
        async with self.slots:
            check()
            if ready:=self.file_meta(key):
                return ready
            u=self.upload(key)
            ensure(u and u['offset']==u['size'] and u['updated']>time.time()-TTL,'Загрузка не завершена.')
            raw=b''.join(r[0] for r in self.db.execute('SELECT data FROM sf_parts WHERE upload=? ORDER BY offset',(key,)))
            ensure(len(raw)==u['size'])
            digest=hashlib.sha256(raw).hexdigest()
            if ready:=self.reused(key,digest,u['mime']):
                return ready
            try:
                thumb,safe,*pages=await asyncio.to_thread(render,raw,u['mime'])
            except Exception:
                check()
                if ready:=self.file_meta(key):
                    return ready
                self.drop_upload(key)
                raise PolicyError('Не удалось открыть файл. Проверьте формат, размер и защиту PDF. Максимум 16 страниц.')
            check()
            # Another request may have finished this ticket or identical bytes.
            # No await from this second check through the atomic write.
            if ready:=self.file_meta(key):
                return ready
            if ready:=self.reused(key,digest,u['mime']):
                return ready
            cost=len(thumb)+len(safe)+len(raw)+sum(map(len,pages))
            ensure(self.upload(key) and self.quota()+cost<=MAX_TOTAL,'Не удалось сохранить файл. Проверьте место.')
            with atomic(self.db):
                self.db.execute('INSERT INTO sf_files VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',
                    (key,self.uid,'',0,u['mime'],len(raw),len(pages) or 1,digest,raw,safe,thumb,cost,time.time()))
                self.db.executemany('INSERT INTO sf_file_pages VALUES(?,?,?)',((key,i,v) for i,v in enumerate(pages,1)))
                self.drop_upload(key)
            return self.file_meta(key)

    def pixels(self,d):
        ensure(set(d)=={'action','id','page'} and type(d['page']) is int)
        page=d['page']
        key=token(d['id'])
        info=self.file_meta(key)
        ensure(info and 0<=page<=info['pages'],'Файл недоступен. Обновите список.')
        if page==0:
            row=self.db.execute('SELECT thumb FROM sf_files WHERE id=? AND owner=?',(key,self.uid)).fetchone()
        elif info['mime']=='application/pdf':
            row=self.db.execute('SELECT pixels FROM sf_file_pages WHERE file=? AND page=?',(key,page)).fetchone()
        else:
            row=self.db.execute('SELECT safe FROM sf_files WHERE id=? AND owner=?',(key,self.uid)).fetchone()
        ensure(row)
        return web.Response(body=row[0],content_type='image/jpeg')

    def invalidate(self,work_id):
        # A revision change revokes any outstanding approval, including an upload in progress.
        rows=self.db.execute("""SELECT lead,detail,state FROM sf_reviews
                     WHERE state IN ('draft','queued','manual','sending') AND instr(detail,?)>0""",
                     (work_id,)).fetchall()
        for row in rows:
            e=json.loads(row['detail'])
            picks=e.get('works',[])
            keep=[p for p in picks if p['id']!=work_id]
            if len(keep)==len(picks):
                continue
            ensure(row['state']!='sending','Дождитесь результата отправки.')
            e.update(works=keep,pickRev=e.get('pickRev',0)+1)
            self.db.execute("""UPDATE sf_reviews SET detail=?,reason='Работа изменилась. Проверьте подборку',
                    state=CASE WHEN state='queued' THEN 'draft' ELSE state END WHERE lead=?""",
                    (json.dumps(e),row['lead']))

    def edit(self,d):
        ensure(set(d)=={'action','op','id','rev'} | (set() if d['action']=='delete' else
                 {'title','description','tags','link','category','files','cover','enabled'}))
        op=token(d['op'])
        sig=hashlib.sha256(json.dumps(d,sort_keys=True).encode()).hexdigest()
        old=self.db.execute('SELECT * FROM sf_work_ops WHERE owner=? AND op=?',(self.uid,op)).fetchone()
        if old:
            ensure(sig==old['fingerprint'],'Данные изменились. Обновите список.')
            return json.loads(old['response'])
        ensure(type(d['rev']) is int and isinstance(d['id'],str))
        existing=d['id']!=''
        key=token(d['id']) if existing else secrets.token_hex(16)
        items=self.catalog()
        current=items.get(key)
        if existing:
            if not current or current['rev']!=d['rev']:
                raise web.HTTPConflict()
        else:
            ensure(d['action']=='save' and d['rev']==0)
            ensure(len(items)<MAX_PROJECTS,'В библиотеке уже 300 работ.')
        ids=[]
        with atomic(self.db):
            if existing:
                self.invalidate(key)
            if d['action']=='delete':
                self.db.execute('DELETE FROM sf_works WHERE id=? AND owner=?',(key,self.uid))
            else:
                name=text(d['title'],90)
                desc=text(d['description'],700,True)
                address=link(d['link'])
                ensure(name,'Укажите название работы.')
                ensure(isinstance(d['category'],str) and d['category'] in ORDER,'Выберите категорию.')
                ensure(type(d['enabled']) is bool and isinstance(d['tags'],list) and len(d['tags'])<=20,
                       'Допустимо до 20 тегов.')
                tags=list(dict.fromkeys(text(t,36).lower() for t in d['tags']))
                ensure(all(tags),'Проверьте теги.')
                ensure(isinstance(d['files'],list) and len(d['files'])<=8,'Для проекта выберите до 8 файлов.')
                ids=[token(i) for i in d['files']]
                ensure(len(set(ids))==len(ids),'В работе повторяется файл.')
                ensure(ids or address,'Добавьте файлы или ссылку на кейс.')
                ensure(d['cover'] in (ids or ['']),'Выберите обложку из файлов проекта.')
                ensure(not any(address and v['link']==address and k!=key for k,v in items.items()),
                       'Такой кейс уже сохранён.')
                for pos,fid in enumerate(ids):
                    ensure(self.db.execute("""UPDATE sf_files SET project=?,pos=?,updated=? WHERE id=? AND owner=?
                        AND (project=? OR (project='' AND updated>?))""",
                        (key,pos,time.time(),fid,self.uid,key,time.time()-TTL)).rowcount==1,
                        'Файл недоступен или уже прикреплён. Обновите работу.')
                self.db.execute("""INSERT OR REPLACE INTO sf_works VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                    (key,self.uid,d['rev']+1,time.time(),name,desc,d['category'],json.dumps(tags),address,d['cover'],d['enabled']))
            if current:
                for f in current['files']:
                    if f['id'] not in ids:
                        self.forget(f['id'])
            result=dict(id=key,rev=d['rev']+1)
            self.db.execute('INSERT INTO sf_work_ops VALUES(?,?,?,?,?)',(self.uid,op,sig,json.dumps(result),time.time()))
        return result

    async def api(self,d,check):
        check()
        op=d.get('action')
        if op=='list' and len(d)==1:
            result=dict(items=list(self.catalog().values()),used=self.quota(),limit=MAX_TOTAL)
        elif op=='begin':
            result=self.begin(d)
        elif op=='finish':
            result=await self.finish(d,check)
        elif op=='image':
            return self.pixels(d)
        elif op in ('save','delete'):
            result=self.edit(d)
        else:
            raise PolicyError('Неизвестное действие.')
        return web.json_response(result)


    def suggest(self,e,services,body):
        if not e.get('draft') or not self.core.s.owner_user_id:
            return
        picks=match_works(self.catalog().values(),services,body)
        e.update(works=picks,pickRev=int(bool(picks)),allowedMedia=formats(body))

    def present(self,e,catalog=None):
        result=[]
        added=False
        if e.get('works'):
            if catalog is None:
                catalog=self.catalog()
            for pick in e['works']:
                w=catalog.get(pick['id'])
                if w and w['enabled'] and w['rev']==pick['rev']:
                    is_pdf=any(f['mime']=='application/pdf' and f['id']==pick['file'] for f in w['files'])
                    side=bool(pick['file']!='link' and w['link'] and 'caseLinks' in e and
                              'link' in e.get('allowedMedia',[]) and (is_pdf or not added))
                    if side:added=True
                    result.append({**pick,'title':w['title'],'link':w['link'] if pick['file']=='link' else '',
                                   'caseLink':w['link'] if side else '',
                                   'category':w['category'],'cover':w['cover'],
                                   'pdf':is_pdf})
        return result

    def change(self,d,profile):
        ensure(set(d)=={'action','id','pickRev','works'} and type(d['id']) is int and 0<d['id']<2**53
               and isinstance(d['works'],list) and len(d['works'])<=3 and type(d['pickRev']) is int)
        with atomic(self.db):
            row=self.db.execute('SELECT r.*,l.text FROM sf_reviews r JOIN leads l ON l.id=r.lead WHERE r.lead=?',(d['id'],)).fetchone()
            ensure(row and row['state'] in ('draft','manual') and row['revision']==profile['rev'])
            e=json.loads(row['detail'])
            ensure(e.get('draft'))
            if d['pickRev']!=e.get('pickRev',0):
                raise web.HTTPConflict()
            items=self.catalog()
            e["allowedMedia"]=formats(row["text"])
            picks=[]
            for x in d['works']:
                ensure(isinstance(x,dict) and set(x)=={'id','file','rev'} and type(x['rev']) is int)
                w=items.get(token(x['id']))
                ensure(w and w['enabled'] and w['rev']==x['rev'],'Работа изменилась. Откройте подборку заново.')
                ensure(not any(p['id']==w['id'] for p in picks),'Проект уже выбран.')
                ensure(x['file'] in choices(w,e['allowedMedia']),
                       'Проверьте вложение.')
                picks.append({**x,'why':'Выбрано вручную'})
            e.update(works=picks,pickRev=d['pickRev']+1)
            self.payload(e,False)
            self.db.execute('UPDATE sf_reviews SET detail=? WHERE lead=?',(json.dumps(e),d['id']))
            self.core.outbox.event('portfolio','Изменена подборка работ',d['id'])

    def payload(self,e,load=True):
        picks=self.present(e)
        ensure(len(picks)==len(e.get('works',[]))<=3,'Подборка устарела. Обновите отклик.')
        caption=e['draft']
        files=[]
        for i,p in enumerate(picks,1):
            url=p['link'] or (e.get('caseLinks') and p.get('caseLink',''))
            if url and url not in caption.split():
                caption+='\n'+url
            if p['file']!='link' and load:
                r=self.db.execute('SELECT safe,mime FROM sf_files WHERE id=? AND owner=? AND project=?',
                                  (p['file'],self.uid,p['id'])).fetchone()
                ensure(r,'Проверьте вложения.')
                files.append((r[0],r[1]=='application/pdf'))
        ensure(len(caption.encode('utf-16-le'))<=2*1024,'Сократите ссылки или выберите меньше работ.')
        return caption,files

