"""Only Windows owner endpoints can arm this queue. Never driven by message buttons."""
from __future__ import annotations

import asyncio
from contextlib import contextmanager
import json
import secrets
import time
from telethon import errors, functions, types, utils

from qualify import ORDER, assess, defaults, fingerprint
from sf import analyze
import work_send

# Release-level gate. No API payload or persisted setting can enable automatic messages.
AUTO_ENABLED = False
from sf.models import SERVICE_LABELS

SCHEMA = """
CREATE TABLE IF NOT EXISTS sf_reviews(
 lead INTEGER PRIMARY KEY, detail TEXT NOT NULL, state TEXT NOT NULL,
 reason TEXT NOT NULL, uid INTEGER NOT NULL, fingerprint TEXT NOT NULL,
 revision INTEGER NOT NULL, created REAL NOT NULL, due REAL NOT NULL,
 attempt REAL, nonce INTEGER UNIQUE, origin TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS sf_posted ON leads(posted_at);
CREATE INDEX IF NOT EXISTS sf_due ON sf_reviews(state,due);
CREATE INDEX IF NOT EXISTS sf_attempt ON sf_reviews(attempt);
CREATE INDEX IF NOT EXISTS sf_target ON sf_reviews(uid,attempt);
CREATE INDEX IF NOT EXISTS sf_content ON sf_reviews(fingerprint);
CREATE TABLE IF NOT EXISTS sf_actions(
 seq INTEGER PRIMARY KEY, ts REAL NOT NULL, lead INTEGER, action TEXT, reason TEXT);
CREATE TRIGGER IF NOT EXISTS sf_record AFTER UPDATE OF state ON sf_reviews
 WHEN OLD.state<>NEW.state BEGIN
 INSERT INTO sf_actions(ts,lead,action,reason) VALUES(strftime('%s','now'),NEW.lead,NEW.state,NEW.reason);
 END;
CREATE TRIGGER IF NOT EXISTS sf_cancel_mark AFTER INSERT ON sf_marks
 WHEN NEW.replied IS NOT NULL OR NEW.rating='no' BEGIN
 UPDATE sf_reviews SET state='cancelled',reason='Отметка владельца' WHERE lead=NEW.lead AND state IN ('queued','draft');
 END;
CREATE TRIGGER IF NOT EXISTS sf_cancel_edit AFTER UPDATE ON sf_marks
 WHEN NEW.replied IS NOT NULL OR NEW.rating='no' BEGIN
 UPDATE sf_reviews SET state='cancelled',reason='Отметка владельца' WHERE lead=NEW.lead AND state IN ('queued','draft');
 END;
"""
class PolicyError(Exception):
    pass

def ensure(value,reason='Проверьте параметры.'):
    if not value:
        raise PolicyError(reason)

@contextmanager
def atomic(db):
    db.execute('BEGIN IMMEDIATE')
    try:
        yield
        db.execute('COMMIT')
    except BaseException:
        if db.in_transaction:
            db.execute('ROLLBACK')
        raise

def online(c):
    return (c.reader.state=='online' and c.reader.client is not None and
            getattr(c.reader.me,'id',0)==c.s.owner_user_id and bool(c.s.owner_user_id))

def restricted(m):
    return any(getattr(m,x,None) for x in ('out','via_bot_id','post','fwd_from','reply_markup','noforwards',
                    'media','action','edit_date','reply_to','via_business_bot_id')) or any(
        not isinstance(x,(types.MessageEntityBold,types.MessageEntityItalic,types.MessageEntityMention))
        for x in (m.entities or []))

class Outbox:
    def __init__(self,c):
        self.core=c
        from commercial import Offers
        self.offers=Offers(self)
        self.store=c.db
        self.db=c.db.db
        self.db.executescript(SCHEMA)
        self.store.has_outbox=True
        self.lock=asyncio.Lock()
        self.clock=time.time
        self.db.execute("""UPDATE sf_reviews SET state='uncertain',reason='Прервано. Проверьте диалог без повтора'
                           WHERE state='sending'""")
        self.db.execute("""UPDATE sf_reviews SET state='manual',reason='Срок для подтверждения истёк'
                           WHERE state='draft' AND created<?""",(self.clock()-3600,))
        if self.profile()['mode']=='auto':
            self.stop('После перезапуска автоматика выключена')
        else:
            self.db.execute("""UPDATE sf_reviews SET state='cancelled',reason='Перезапуск. Автоповтора нет'
                               WHERE state='queued'""")

    def profile(self):
        raw=self.store.get_kv('flow17')
        return json.loads(raw) if raw else defaults(self.core.s.filters)

    def event(self,action,reason='',lid=None):
        self.db.execute('INSERT INTO sf_actions(ts,lead,action,reason) VALUES(?,?,?,?)',
                        (self.clock(),lid,action,reason))

    def apply(self,p,reason):
        p['rev']+=1
        with atomic(self.db):
            self.store.set_kv('flow17',json.dumps(p))
            self.store.set_kv('flow17_from',str(int(time.time())))
            self.db.execute("UPDATE sf_reviews SET state='cancelled',reason=? WHERE state IN ('queued','draft')",(reason,))
            self.event(p['mode'],reason)

    def stop(self,reason='Остановлено владельцем'):
        p=self.profile()
        p.update(mode='search',sources=[])
        self.apply(p,reason)

    def save(self,d):
        p=d.get('profile')
        ensure(set(d)=={'action','profile','confirm'} and isinstance(p,dict) and set(p)==set(defaults(self.core.s.filters)))
        ensure(type(p['rev']) is int and p['rev']==self.profile()['rev'],'Настройки изменились. Откройте их ещё раз.')
        ensure(p['mode'] in ('search','draft','auto') and all(type(p[k]) is bool for k in ('remote','unknown')))
        ensure(p['mode']!='auto' or AUTO_ENABLED,'В этой версии требуется подтверждение владельца.')
        for k,lo,hi in [('hour',1,3),('day',1,10),('threshold',85,100),('minimum',0,50_000_000)]:
            ensure(type(p[k]) is int and lo<=p[k]<=hi)
        for k in ('services','include','exclude','locations','sources'):
            a=p[k]
            ensure(isinstance(a,list) and len(a)<=64 and all(isinstance(w,str) and 0<len(w.strip())<=64 for w in a)
                   and len(set(a))==len(a))
        ensure(p['services'] and set(p['services'])<=set(ORDER))
        available={s.id for s in self.core.s.sources if s.enabled and s.chat_id!=self.core.s.bot_chat_id}
        ensure(set(p['sources'])<=available,'Проверьте список доступных источников.')
        if p['mode']=='search':
            p['sources']=[]
        else:
            ensure(d['confirm']=='allow-'+p['mode'] and self.core.engine.running,
                   'Включите поиск и подтвердите выбранный режим.')
            if p['mode']=='auto':
                ensure(p['sources'] and online(self.core),'Укажите разрешённый источник и проверьте связь.')
            ensure(float(self.store.get_kv('flow_pause','0'))<=self.clock(),'Telegram ограничил отправку. Дождитесь окончания паузы.')
        # Resaving an unchanged profile must never cancel an existing draft
        # or invalidate another open editor. Checkbox order has no meaning.
        old=self.profile()
        if all((set(v)==set(old[k]) if isinstance(v,list) else v==old[k])
               for k,v in p.items()):
            return
        self.apply(p,'Сохранены новые правила')

    def info(self,d):
        ensure(set(d)<={'action','id','before','view'})
        lid=d.get('id',0)
        before=d.get('before',0)
        view=d.get('view','active')
        ensure(all(type(i) is int and 0<=i<2**53 for i in [lid,before]) and view in ('active','all','events'))
        rows=self.db.execute("""SELECT r.lead,r.state,r.reason,r.detail,r.due,l.source_title,l.text
            FROM sf_reviews r JOIN leads l ON l.id=r.lead WHERE
              r.lead<? AND (?=0 OR r.lead=?) AND
              (?=0 OR r.state IN ('queued','draft','manual','sending','uncertain'))
              ORDER BY r.lead DESC LIMIT 21""",
            (before or 2**53,lid,lid,int(not lid and view=='active'))).fetchall() if view!='events' else []
        catalog=None
        def render(row):
            nonlocal catalog
            a=json.loads(row['detail'])
            if a.get('works'):
                if catalog is None:
                    catalog=self.core.works.catalog()
                a['works']=self.core.works.present(a,catalog)
            return dict(id=row['lead'],state=row['state'],why=row['reason'],review=a,source=row['source_title'],
                        text=row['text'][:4096] if lid else row['text'][:640],due=int(row['due']*1000))
        audit=self.db.execute("""SELECT seq,ts,lead,action,reason FROM sf_actions WHERE seq<?
            ORDER BY seq DESC LIMIT 41""",(before or 2**53,)).fetchall() if view=='events' else []
        return dict(profile=self.profile(),labels={**SERVICE_LABELS,'integration':'Интеграции'},
                    items=[] if view=='events' else [render(r) for r in rows[:20]],
                    before=(audit[39]['seq'] if len(audit)>40 else 0) if view=='events' else
                    (rows[19]['lead'] if len(rows)>20 else 0),events=[dict(r) for r in audit[:40]],
                    pause=int(float(self.store.get_kv('flow_pause','0'))*1000))

    def api(self,d):
        op=d.get('action')
        if op in ('business','business-save','rewrite'):
            return self.offers.api(d)
        if op=='info':
            return self.info(d)
        if op=='select':
            self.core.works.change(d,self.profile())
            return self.info(dict(action='info',id=d['id']))
        if op=='save':
            self.save(d)
        elif op=='stop':
            self.stop()
        elif op in ('approve','cancel'):
            lid=d.get('id')
            ensure(set(d)-({'pickRev'} if op=='approve' else set())=={'action','id','rev'} and type(lid) is int and 0<lid<2**53)
            p=self.profile()
            ensure(type(d['rev']) is int and d['rev']==p['rev'],'Настройки изменились. Обновите список.')
            r=self.db.execute('SELECT * FROM sf_reviews WHERE lead=?',(lid,)).fetchone()
            ensure(r and r['state'] in ('queued','draft','manual'),'Запись уже обработана.')
            if op=='approve':
                ensure(r['state']=='draft' and r['revision']==p['rev'] and self.core.engine.running
                       and p['mode']!='search' and self.clock()-r['created']<=3600
                       and json.loads(r['detail'])['sendable'],'Нужна ручная проверка.')
                review=json.loads(r['detail'])
                if type(d.get('pickRev',0)) is not int or d.get('pickRev',0)!=review.get('pickRev',0):
                    from aiohttp import web
                    raise web.HTTPConflict()
                ensure(review.get('owner',self.core.works.uid)==self.core.works.uid)
                caption,_=self.core.works.payload(review,False)
                # Bind the exact caption, attachments and version to owner approval.
                review['approvedCopy']=[caption,review.get('works',[]),review.get('pickRev',0)]
                self.db.execute('UPDATE sf_reviews SET detail=? WHERE lead=?',(json.dumps(review),lid))
                self.event('approve','Подтверждение владельца',lid)
                self.db.execute("""UPDATE sf_reviews SET state='queued',origin='approved',due=?,
                    reason='Подтверждено владельцем' WHERE lead=? AND state='draft'""",(self.clock()+10,lid))
            else:
                self.set(lid,'cancelled','Отменено владельцем')
        else:
            raise PolicyError('Действие недоступно.')
        return self.info({'action':'info'})

    def set(self,lid,state,why):
        self.db.execute('UPDATE sf_reviews SET state=?,reason=? WHERE lead=?',(state,why,lid))

    async def accept(self,inc):
        c=self.core
        if not c.engine.running:
            return 'not_running'
        if self.store.seen_message(inc.chat_id,inc.msg_id):
            return 'duplicate'
        now=self.clock()
        p=self.profile()
        v,e=assess(inc,p,now,c.s.filters.max_age_minutes)
        status='rejected' if not v.relevant else 'stale' if now-inc.posted_at>43200 else 'new'
        key=analyze.dedupe_key(inc.text,v.contact)
        fp=fingerprint(inc.text)
        with atomic(self.db):
            lid=self.store.claim_lead(key,inc.chat_id,inc.msg_id,dict(source_id=inc.source_id,
                source_title=inc.source_title,text=inc.text[:4096],link=inc.link,services=json.dumps(v.services),
                confidence=v.confidence,contact_json=v.contact.to_json(),status=status,note=v.reason,
                posted_at=inc.posted_at,received_at=inc.received_at,analyzed_at=self.clock(),
                expired=int(v.expired),budget=v.budget or 0,created_at=now))
            self.store.set_progress(inc.chat_id,inc.msg_id)
            if lid is None:
                return 'duplicate'
            state='search' if status=='new' else status
            reason=e['reason']
            allowed=inc.source_id in p['sources']
            if state=='search' and p['mode']!='search':
                state='manual'
                if not allowed:
                    reason='Проверьте правила источника'
                elif e['sendable'] and inc.author_user_id!=c.s.owner_user_id:
                    state='queued' if AUTO_ENABLED and p['mode']=='auto' and e['auto'] else 'draft'
                    if inc.posted_at<float(self.store.get_kv('flow17_from','0')) or getattr(inc,'restored',False):
                        state,reason='draft','Восстановленное объявление. Требуется подтверждение'
                    if self.db.execute("SELECT 1 FROM sf_reviews WHERE fingerprint=? LIMIT 1",(fp,)).fetchone():
                        state,reason='manual','Возможный повтор заказа'
                if inc.author_user_id==c.s.owner_user_id:
                    reason='Собственная публикация'
            else:
                e['draft']=''
            if state in ('draft','manual'):
                if c.s.owner_user_id:
                    business=self.offers.get()
                    terms=business['services'][e.get('offerTopic') or e['topic']]
                    e.update(owner=c.s.owner_user_id,businessRev=business['rev'],caseLinks=True)
                    if not terms['active']:
                        state,reason='manual','Услуга отключена в коммерческом профиле'
                        e.update(draft='',sendable=False)
                    elif terms['confirmed'] and e.get('budget') and e['budget']<terms['minimum']:
                        state,reason='manual','Бюджет ниже вашего минимума. Сверьте объём.'
                        e['sendable']=False
                c.works.suggest(e,v.services,inc.text)
            if status=='stale':
                reason='Истёк срок хранения в ленте'
            self.db.execute("""INSERT INTO sf_reviews(lead,detail,state,reason,uid,fingerprint,revision,created,due,origin)
                               VALUES(?,?,?,?,?,?,?,?,?,?)""",
                            (lid,json.dumps(e,ensure_ascii=False),state,reason,inc.author_user_id,fp,p['rev'],now,now+60,p['mode']))
            if state in ('queued','draft','manual'):
                self.event(state,reason,lid)
        if status!='new':
            return status
        return await c.engine._proceed(lid)

    def current(self,r):
        c=self.core
        p=self.profile()
        s=next((x for x in c.s.sources if x.id==r['source_id'] and x.enabled and x.chat_id==r['chat_id']),None)
        state=self.db.execute("""SELECT r.state,m.replied,m.rating,l.sent_at,r.detail FROM sf_reviews r
            JOIN leads l ON l.id=r.lead LEFT JOIN sf_marks m ON m.lead=r.lead WHERE r.lead=?""",(r['lead'],)).fetchone()
        return (state and state[0]=='queued' and not state[1] and state[2]!='no' and not state[3] and state[4]==r['detail']
            and c.engine.running and c.s.running and online(c) and c.bot.online and c.reader.live_ready.is_set()
            and s and s.id in p['sources'] and s.id not in c.reader.problems and s.chat_id!=c.s.bot_chat_id
            and r['revision']==p['rev'] and r['uid'] and r['uid']!=c.s.owner_user_id
            and p['mode']!='search' and (r['origin']=='approved' or (AUTO_ENABLED and p['mode']=='auto'))
            and 0<=self.clock()-r['posted_at']<=min(3600,c.s.filters.max_age_minutes*60)
            and self.clock()>=float(self.store.get_kv('flow_pause','0')))

    def within_limits(self,r):
        now=self.clock()
        p=self.profile()
        counts=self.db.execute("""SELECT count(*),sum(attempt>?),max(attempt) FROM sf_reviews
                                  WHERE attempt>?""",(now-3600,now-86400)).fetchone()
        if counts[0]>=p['day'] or (counts[1] or 0)>=p['hour'] or (counts[2] and now-counts[2]<300):
            return False
        return not self.db.execute("""SELECT 1 FROM sf_reviews WHERE attempt IS NOT NULL
            AND (fingerprint=? OR (uid=? AND attempt>?)) LIMIT 1""",(r['fingerprint'],r['uid'],now-30*86400)).fetchone()

    async def inspect(self,r,client):
        c=self.core
        entity=await client.get_entity(r['chat_id'])
        if not c.reader._eligible_chat(entity) or utils.get_peer_id(entity)!=r['chat_id']:
            return None
        m=await client.get_messages(entity,ids=r['msg_id'])
        if (not m or m.id!=r['msg_id'] or m.chat_id!=r['chat_id'] or m.message!=r['text'] or
                m.sender_id!=r['uid'] or restricted(m)):
            return None
        user=await client.get_entity(types.PeerUser(r['uid']))
        if (not isinstance(user,types.User) or user.id!=r['uid'] or not user.access_hash
                or any(getattr(user,k,None) for k in ('is_self','bot','scam','fake','deleted','restricted','min','contact_require_premium','send_paid_messages_stars'))):
            return None
        inc=await c.reader._to_incoming(m,next(x for x in c.s.sources if x.id==r['source_id']),self.clock())
        if not inc or inc.author_user_id!=user.id:
            return None
        v,e=assess(inc,self.profile(),self.clock(),c.s.filters.max_age_minutes)
        saved=json.loads(r['detail'])
        if not (v.relevant and e['sendable'] and e['target']==(user.username or '').lower()
                and saved.get('owner',c.works.uid)==c.works.uid):
            return None
        if r['origin']=='approved':
            caption,_=c.works.payload(saved,False)
            if saved.get('approvedCopy')!=[caption,saved.get('works',[]),saved.get('pickRev',0)]:
                return None
        elif not (AUTO_ENABLED and e['auto'] and e['draft']==saved.get('draft') and not saved.get('edited')):
            return None
        # Even a manually answered conversation outside the app suppresses dispatch.
        peer=types.InputPeerUser(user.id,user.access_hash)
        recent=await client.get_messages(peer,limit=0)
        if getattr(recent,'total',None)!=0:
            return None
        return peer

    def halt(self,seconds):
        self.store.set_kv('flow_pause',str(self.clock()+max(seconds,60)))
        self.stop('Пауза по ограничению Telegram. Нужна проверка владельца.')

    async def dispatch(self):
        if self.lock.locked():
            return
        async with self.lock:
            r=self.db.execute("""SELECT r.*,l.source_id,l.chat_id,l.msg_id,l.text,l.posted_at
              FROM sf_reviews r JOIN leads l ON l.id=r.lead WHERE r.state='queued' AND r.due<=?
              ORDER BY r.due,r.lead LIMIT 1""",(self.clock(),)).fetchone()
            if not r:
                return
            lid=r['lead']
            if not self.current(r):
                self.set(lid,'manual','Нет связи, доступа или истёк срок')
                return
            if not self.within_limits(r):
                self.set(lid,'manual','Лимит, повтор или недавний контакт')
                return
            client=self.core.reader.client
            sent=False
            try:
                peer=await asyncio.wait_for(self.inspect(r,client),12)
                if not self.current(r) or client is not self.core.reader.client or not peer or not self.within_limits(r):
                    self.db.execute("""UPDATE sf_reviews SET state='manual',reason='Изменение, прежний диалог или потеря доступа'
                                       WHERE lead=? AND state='queued'""",(lid,))
                    return
                review=json.loads(r['detail'])
                if review.get('works') and r['origin']!='approved':
                    raise PolicyError('Нужно подтверждение работ.')
                caption,files=self.core.works.payload(review)
                def valid():
                    return self.current(r) and client is self.core.reader.client and self.within_limits(r)
                request,ids=await asyncio.wait_for(work_send.prepare(client,peer,caption,files,valid),150)
                if files:
                    # Upload can take time. Re-read the post and dialogue before committing.
                    if not valid() or await asyncio.wait_for(self.inspect(r,client),12)!=peer:
                        raise PolicyError('Запись изменилась.')
                if not valid():
                    raise PolicyError('Подтверждение устарело.')
                nonce=ids[0]
                review['attemptIds']=ids
                # No await between final check and durable claim. Unknown RPC results are terminal.
                if not self.db.execute("""UPDATE sf_reviews SET state='sending',nonce=?,attempt=?,detail=?,reason='Запрос Telegram'
                    WHERE lead=? AND state='queued' AND attempt IS NULL""",(nonce,self.clock(),json.dumps(review),lid)).rowcount:
                    return
                sent=True
                result=await asyncio.wait_for(client(request),18)
                mid=work_send.confirmed(result,ids)
                if type(mid) is not int or mid<=0:
                    self.set(lid,'uncertain','Нет подтверждения. Без повтора')
                    self.stop('Неизвестен результат отправки. Проверьте диалог.')
                    return
                with atomic(self.db):
                    self.store.update_lead(lid,sent_at=self.clock(),sent_msg_id=mid)
                    self.set(lid,'sent','Telegram подтвердил приём')
            except (errors.FloodWaitError,errors.FloodPremiumWaitError,errors.SlowModeWaitError,errors.PeerFloodError) as exc:
                self.set(lid,'blocked','Ограничение Telegram')
                self.halt(getattr(exc,'seconds',86400) or 86400)
            except (errors.UserPrivacyRestrictedError,errors.UserBannedInChannelError,errors.ChatWriteForbiddenError,
                    errors.ChannelPrivateError,errors.UserIsBlockedError):
                self.set(lid,'blocked','Ограничение доступа. Без повтора')
            except Exception:
                if sent:
                    self.set(lid,'uncertain','Нет подтверждения. Без повтора')
                    self.stop('Нет ответа Telegram. Проверьте диалог.')
                else:
                    self.db.execute("""UPDATE sf_reviews SET state='manual',reason='Проверка Telegram не удалась'
                                       WHERE lead=? AND state='queued'""",(lid,))

    async def worker(self):
        while True:
            await asyncio.sleep(4)
            try:
                self.db.execute("""UPDATE sf_reviews SET state='manual',reason='Срок подтверждения истёк'
                    WHERE state='draft' AND EXISTS (SELECT 1 FROM leads WHERE id=sf_reviews.lead AND posted_at<?)""",
                    (self.clock()-min(3600,self.core.s.filters.max_age_minutes*60),))
                await self.dispatch()
            except Exception:
                self.stop('Сбой очереди. Нужна проверка владельца')
                self.db.execute("UPDATE sf_reviews SET state='uncertain',reason='Проверьте диалог' WHERE state='sending'")
