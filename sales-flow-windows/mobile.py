"""Server-owned v4 views. Annotations never touch the Telegram delivery state."""
from __future__ import annotations
from datetime import datetime, timedelta
import json
import re
import time

from aiohttp import web
from sf import analyze
from sf.models import SERVICE_LABELS as BASE_LABELS, Incoming
SERVICE_LABELS={**BASE_LABELS,'integration':'Интеграции'}
from sf.store import Store

# The old tables remain compatible with 0.1.5. A log item for a duplicate
# references the original, never a second copy of the contact or message.
SCHEMA = """
BEGIN IMMEDIATE;
CREATE TABLE IF NOT EXISTS sf_marks(
 lead INTEGER PRIMARY KEY, star INTEGER NOT NULL DEFAULT 0,
 replied REAL, rating TEXT, version INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS sf_journal(
 seq INTEGER PRIMARY KEY, lead INTEGER NOT NULL, stamp REAL NOT NULL,
 duplicate INTEGER NOT NULL DEFAULT 0, source TEXT, chat INTEGER, msg INTEGER
);
CREATE UNIQUE INDEX IF NOT EXISTS sf_original ON sf_journal(lead) WHERE duplicate=0;
CREATE UNIQUE INDEX IF NOT EXISTS sf_repeat ON sf_journal(chat,msg) WHERE duplicate=1;
CREATE INDEX IF NOT EXISTS sf_time ON sf_journal(duplicate,stamp);
CREATE INDEX IF NOT EXISTS sf_created ON leads(created_at,status);
CREATE INDEX IF NOT EXISTS sf_delivery ON leads(status,notified_at,notify_tries);
CREATE INDEX IF NOT EXISTS sf_reply_time ON sf_marks(replied);
CREATE TRIGGER IF NOT EXISTS sf_log_insert AFTER INSERT ON leads BEGIN
 INSERT INTO sf_journal(lead,stamp) VALUES(NEW.id,COALESCE(NEW.created_at,0));
END;
CREATE TRIGGER IF NOT EXISTS sf_log_delete AFTER DELETE ON leads BEGIN
 DELETE FROM sf_journal WHERE lead=OLD.id;
 DELETE FROM sf_marks WHERE lead=OLD.id;
END;
INSERT OR IGNORE INTO sf_journal(lead,stamp)
 SELECT id,COALESCE(created_at,0) FROM leads WHERE
 NOT EXISTS(SELECT 1 FROM sf_journal j WHERE j.lead=leads.id AND j.duplicate=0) ORDER BY id;
COMMIT;
"""
ORDER = "l.status NOT IN ('rejected','stale')"
REPLY = "COALESCE(l.sent_at,m.replied)"
COLUMNS = """l.id, l.source_title,l.text,l.contact_json,l.services,l.budget,l.created_at,
              l.status,l.sent_at,m.star,m.replied,m.rating,m.version"""
JOIN = " FROM leads l NOT INDEXED LEFT JOIN sf_marks m ON m.lead=l.id "
HANDLE = re.compile(r'(?<![\w.@/])(?:@|(?:https?://)?(?:www\.)?(?:t|telegram)\.me/)([a-z][a-z0-9_]{0,31})(?![a-z0-9_]|/[^\s.,!?])', re.I)
DIRECT = re.compile(r'(?:@|(?:https?://)?(?:www\.)?(?:t|telegram)\.me/)?([a-z][a-z0-9_]{0,31})/?(?:[?#][^\s]*)?',re.I)
IGNORE = {'durov','joinchat','telegram','username'}


def require(ok):
    if not ok:
        raise web.HTTPBadRequest()


def number(x, low=0, high=2**53-1):
    require(type(x) is int and low <= x <= high)
    return x


def bounds(period, now):
    number(period,0,3)
    day = datetime.fromtimestamp(now).replace(hour=0,minute=0,second=0,microsecond=0)
    return (0 if period == 3 else (day-timedelta(days=[0,1,6][period])).timestamp(),
            (day if period == 1 else day+timedelta(days=1)).timestamp())


def unpack(raw, default):
    try:
        v = json.loads(raw)
        if isinstance(v,type(default)):
            return v
    except (ValueError,TypeError,RecursionError):
        pass
    return default


def contact(raw):
    value=unpack(raw,{})
    user=value.get('username')
    if not isinstance(user,str) or not re.fullmatch('[a-zA-Z][a-zA-Z0-9_]{0,31}',user):
        user=''
    return user, bool(value.get('ambiguous'))


def normalize(s):
    return s.casefold().replace('ё','е')


def text_match(body, title, raw, services, needle):
    """Match only fields also visible in the card. Never search stored access hashes."""
    body=body or ''
    name=DIRECT.fullmatch(needle)
    if name or needle=='@':
        ids={x.lower() for x in HANDLE.findall(body)}
        username=contact(raw)[0].lower()
        if username and not re.search(r'(?:t|telegram)\.me/'+re.escape(username)+r'/[^\s.,!?]',body,re.I):
            ids.add(username)
        ids={x for x in ids if x not in IGNORE and not x.endswith('bot')}
        if needle=='@':
            return int(bool(ids))
        key=name.group(1).lower()
        if key in ids:
            return 3
        if any(x.startswith(key) for x in ids):
            return 2
    if needle.startswith('@') or re.match(r'^(?:https?://)?(?:www\.)?(?:telegram|t)\.me/',needle):
        return 0
    if needle in normalize(body+' '+(title or '')):
        return 1
    return int(any(needle in normalize(label) for k,label in SERVICE_LABELS.items()
                   if '"'+k+'"' in (services or '')))


def item(row, journal=False):
    user,ambiguous=contact(row['contact_json'])
    keys=[x for x in unpack(row['services'],[]) if isinstance(x,str) and (x in SERVICE_LABELS or x=='integration')]
    status='rejected' if row['status'] in ('rejected','stale') else 'order'
    repeated=journal and row['duplicate']
    when=row['stamp'] if journal else row['created_at']
    # Internal notes, raw contact objects, drafts, message IDs and session data
    # are not included even if the historical DB contains them.
    return dict(id=-row['seq'] if repeated else row['id'],
        original=row['id'] if repeated else None,
        status='duplicate' if repeated else status,
        source=(row['source'] if repeated else row['source_title']) or 'Telegram',
        text=(row['text'] or '')[:8192],when=int((when or 0)*1000),
        replied=int((row['sent_at'] or row['replied'] or 0)*1000),
        sent=bool(row['sent_at']),star=bool(row['star']),rating=row['rating'],
        version=row['version'] or 0,services=keys,contact=user,ambiguous=ambiguous,
        budget=row['budget'] if isinstance(row['budget'],int) else 0,
        why='Срок заявки истёк' if row['status']=='stale' else
            'Публикация не прошла фильтры поиска' if status=='rejected' else
            'Текст соответствует фильтрам поиска')


class MobileStore(Store):
    def __init__(self,path):
        super().__init__(path)
        self.db.executescript(SCHEMA)
        self.db.create_function('sf_match',5,text_match,deterministic=True)
        self._cache={}
        self._epoch=None

    def claim_lead(self,key,chat_id,msg_id,fields):
        with self.lock:
            lid=super().claim_lead(key,chat_id,msg_id,fields)
            if lid is None and not self.seen_message(chat_id,msg_id):
                self.db.execute("""INSERT OR IGNORE INTO sf_journal
                    (lead,stamp,duplicate,source,chat,msg)
                    SELECT id,?,1,?,?,? FROM leads WHERE dedupe_key=?""",
                    (fields.get('created_at') or time.time(),fields.get('source_title'),chat_id,msg_id,key))
            return lid

    def seen_message(self,chat_id,msg_id):
        return super().seen_message(chat_id,msg_id) or self.db.execute(
            "SELECT 1 FROM sf_journal WHERE duplicate=1 AND chat=? AND msg=?",
            (chat_id,msg_id)).fetchone() is not None

    def single(self,ident):
        row=self.db.execute('SELECT '+COLUMNS+JOIN+'WHERE l.id=?',(number(ident,1),)).fetchone()
        if not row:
            raise web.HTTPNotFound()
        return item(row)

    def mark(self,d):
        # Absolute values + optimistic concurrency prevent a stale device from
        # reversing a newer choice. Retries with identical desired values are safe.
        require(set(d)=={'id','field','value','version'})
        lid=number(d['id'],1)
        key,value,version=d['field'],d['value'],number(d['version'])
        require(key in ('star','replied','rating'))
        require(value in ('yes','no',None) if key=='rating' else type(value) is bool)
        with self.lock:
            current=self.single(lid)
            if key=='replied' and hasattr(self,'has_outbox') and self.db.execute(
                "SELECT 1 FROM sf_reviews WHERE lead=? AND state='sending'",(lid,)).fetchone():
                raise web.HTTPConflict()
            require(key=='rating' or current['status']=='order')
            require(key!='replied' or not current['sent'])
            old=bool(current[key]) if key=='replied' else current[key]
            if old==value:
                return current
            if version!=current['version']:
                raise web.HTTPConflict()
            if key=='replied':
                value=time.time() if value else None
            self.db.execute(f"""INSERT INTO sf_marks(lead,{key},version) VALUES(?,?,1)
                ON CONFLICT(lead) DO UPDATE SET {key}=excluded.{key},version=version+1""",(lid,value))
            return self.single(lid)

    def orders(self,d):
        require(not set(d)-{'before','contact','query','mode','period'})
        before=number(d.get('before',0))
        who=d.get('contact','')
        require(isinstance(who,str) and re.fullmatch('[a-z0-9_]{0,32}',who))
        q=d.get('query','')
        require(isinstance(q,str) and len(q)<=160 and not (who and q))
        q=normalize(q.strip())
        mode=d.get('mode','all')
        require(mode in ('all','star','reply','open'))
        start,end=bounds(d.get('period',3),time.time())
        sort=REPLY if mode=='reply' else 'l.created_at'
        cond=[ORDER,sort+'>=?',sort+'<?']
        args=[start,end]
        if mode=='open':
            cond.append(REPLY+' IS NULL')
        if mode=='star':
            cond.append('m.star=1')
        if before:
            if mode=='reply':
                anchor=self.db.execute('SELECT '+REPLY+JOIN+'WHERE l.id=?',(before,)).fetchone()
                if not anchor or anchor[0] is None:
                    raise web.HTTPConflict()
                cond.append('('+REPLY+',l.id)<(?,?)')
                args.extend((anchor[0],before))
            else:
                cond.append('l.id<?')
                args.append(before)
        if who or q:
            # Narrow ASCII username searches before parsing JSON and Unicode text.
            if who or (q.startswith('@') and DIRECT.fullmatch(q)):
                key=who or DIRECT.fullmatch(q).group(1).lower()
                cond.append("(instr(lower(l.contact_json),?) OR instr(lower(l.text),?))")
                args.extend((key,key))
            cond.append('sf_match(l.text,l.source_title,l.contact_json,l.services,?)>0')
            args.append('@'+who if who else q)
        order=(REPLY+' DESC,' if mode=='reply' else '')+'l.id DESC'
        rows=self.db.execute('SELECT '+COLUMNS+JOIN+'WHERE '+' AND '.join(cond)+
                             ' ORDER BY '+order+' LIMIT 61',args).fetchall()
        return dict(items=[item(r) for r in rows[:60]],before=rows[59]['id'] if len(rows)>60 else 0)

    def journal(self,d):
        require(not set(d)-{'before','mode','period'})
        cursor=number(d.get('before',0))
        start,end=bounds(d.get('period',3),time.time())
        mode=d.get('mode','all')
        require(mode in ('all','duplicate','order','rejected'))
        extra={'all':'1','duplicate':'j.duplicate=1','rejected':'j.duplicate=0 AND NOT ('+ORDER+')',
               'order':'j.duplicate=0 AND '+ORDER}[mode]
        sql=('SELECT j.seq,j.stamp,j.duplicate,j.source,'+COLUMNS+
             ' FROM sf_journal j JOIN leads l ON l.id=j.lead LEFT JOIN sf_marks m ON m.lead=l.id '+
             'WHERE j.seq<? AND j.stamp>=? AND j.stamp<? AND '+extra+' ORDER BY j.seq DESC LIMIT 61')
        rows=self.db.execute(sql,(cursor or 2**63-1,start,end)).fetchall()
        return dict(items=[item(r,True) for r in rows[:60]],before=rows[59]['seq'] if len(rows)>60 else 0)

    @property
    def revision(self):
        return str(self.db.total_changes)+'-'+str(int(bounds(0,time.time())[0]))

    def dashboard(self,period):
        now=time.time()
        start,end=bounds(period,now)
        epoch=(self.revision,int(now//60))
        if epoch!=self._epoch:
            self._epoch=epoch
            self._cache.clear()
        if period in self._cache:
            return self._cache[period]
        lo=start or self.db.execute("SELECT MIN(created_at) FROM leads WHERE created_at>0").fetchone()[0] or now
        span=max(1,min(now,end)-lo)
        def bins(key,join):
            arr=[0]*8
            rows=self.db.execute(f"""SELECT min(7,max(0,CAST(({key}-?)*8/? AS INTEGER))),count(*)
                {join} WHERE {ORDER} AND {key}>=? AND {key}<? GROUP BY 1""",(lo,span,start,end))
            for idx,n in rows:
                arr[idx]=n
            return arr
        leads=bins('l.created_at','FROM leads l')
        answers=bins(REPLY,JOIN)
        dup=self.db.execute('SELECT count(*) FROM sf_journal WHERE duplicate=1 AND stamp>=? AND stamp<?',(start,end)).fetchone()[0]
        skip=self.db.execute("SELECT count(*) FROM leads WHERE status IN ('rejected','stale') AND created_at>=? AND created_at<?",(start,end)).fetchone()[0]
        counts=dict(self.db.execute("SELECT source_id,count(*) FROM leads l WHERE "+ORDER+" GROUP BY source_id"))
        ratings=self.db.execute("""SELECT count(*),coalesce(sum(rating='no' AND """+ORDER+"""),0),
            coalesce(sum(rating='yes' AND NOT ("""+ORDER+""")),0)
            FROM sf_marks m JOIN leads l ON l.id=m.lead WHERE rating IS NOT NULL""").fetchone()
        recent=self.db.execute('SELECT '+COLUMNS+JOIN+'WHERE '+ORDER+' ORDER BY l.id DESC LIMIT 7')
        result=dict(period=period,orders=sum(leads),replies=sum(answers),dup=dup,skip=skip,
            leads=leads,answers=answers,counts={k:v for k,v in counts.items() if k},
            stars=self.db.execute("SELECT count(*) FROM sf_marks WHERE star=1").fetchone()[0],
            ratings=list(ratings),recent=[item(r) for r in recent],revision=self.revision)
        self._cache[period]=result
        return result


def preview(core,d):
    require(set(d)=={'text'} and isinstance(d['text'],str) and 0<len(d['text'].strip())<=4096)
    now=time.time()
    inc=Incoming('','Проверка',0,0,d['text'],now,now)
    from qualify import assess
    v,review=assess(inc,core.outbox.profile(),now,core.s.filters.max_age_minutes)
    original=core.db.db.execute('SELECT id FROM leads WHERE dedupe_key=?',
                (analyze.dedupe_key(inc.text,v.contact),)).fetchone()
    return dict(id=0,status='duplicate' if original else 'order' if v.relevant else 'rejected',
        original=original[0] if original else None,when=int(now*1000),source='Проверка текста',
        text=d['text'],services=v.services,contact=v.contact.username,ambiguous=v.contact.ambiguous,
        budget=v.budget or 0,why=str(review['score'])+' / 100 · '+review['reason'])


def mobile_api(core,name,d):
    db=core.db
    if name=='orders':
        return db.orders(d)
    if name=='journal':
        return db.journal(d)
    if name=='dashboard':
        require(set(d)=={'period'})
        return db.dashboard(d['period'])
    if name=='mark':
        return db.mark(d)
    if name=='item':
        require(set(d)=={'id'})
        return db.single(d['id'])
    if name=='preview':
        return preview(core,d)
    raise web.HTTPNotFound()
