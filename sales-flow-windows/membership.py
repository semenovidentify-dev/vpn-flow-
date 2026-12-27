"""Membership only by explicit owner action, never by title or startup retry."""
import asyncio
import hashlib
import re
import secrets
import time
from telethon import errors, functions, types, utils

from outbox import online,ensure,PolicyError

INVITE=re.compile(r'https://(?:t|telegram)\.me/(?:\+|joinchat/)([a-zA-Z0-9_-]{8,128})/?')
BAD_LINK=(errors.InviteHashInvalidError,errors.InviteHashExpiredError,errors.InviteHashEmptyError)
DENIED=(errors.ChannelPrivateError,errors.UserBannedInChannelError,errors.ChatIdInvalidError,
        errors.ChannelInvalidError,errors.UserNotParticipantError)

class Membership:
    def __init__(self,c):
        self.core=c
        self.db=c.db.db
        self.tickets={}
        self.cleanup=None
        self.db.execute("""CREATE TABLE IF NOT EXISTS sf_invites(
             key TEXT PRIMARY KEY, title TEXT NOT NULL, state TEXT NOT NULL, stamp INTEGER NOT NULL)""")
        self.next_check=0

    def pending(self):
        return [dict(r) for r in self.db.execute('SELECT title,state,stamp FROM sf_invites ORDER BY stamp DESC LIMIT 50')]

    def record(self,key,title,state):
        self.db.execute("INSERT OR REPLACE INTO sf_invites VALUES(?,?,?,?)",(key,title[:140],state,int(time.time())))
        self.core.outbox.event('invite',state)

    def verify(self,auth):
        c=self.core
        ensure(c.access.valid(auth,True,c.s.owner_user_id) and c.s.bot_chat_id and online(c),
               'Откройте панель заново и проверьте подключение Telegram на ПК.')

    def ticket(self,auth,payload):
        now=time.monotonic()
        self.tickets={k:v for k,v in self.tickets.items() if v[0]>now}
        while len(self.tickets)>=500:
            del self.tickets[next(iter(self.tickets))]
        if not self.cleanup:
            self.cleanup=asyncio.get_running_loop().call_later(151,self.expire)
        code=secrets.token_urlsafe(24)
        self.tickets[code]=(now+150,hashlib.sha256(auth.encode()).digest(),payload)
        return code

    def expire(self):
        now=time.monotonic()
        self.tickets={k:v for k,v in self.tickets.items() if v[0]>now}
        self.cleanup=None
        if self.tickets:
            delay=max(1,min(v[0] for v in self.tickets.values())-now+1)
            self.cleanup=asyncio.get_running_loop().call_later(delay,self.expire)

    def close(self):
        if self.cleanup:
            self.cleanup.cancel()
        self.tickets.clear()

    def consume(self,d,auth):
        code=d.get('ticket')
        ensure(isinstance(code,str) and len(code)<60)
        item=self.tickets.pop(code,None)
        ensure(item and item[0]>time.monotonic() and item[1]==hashlib.sha256(auth.encode()).digest(),
               'Срок подтверждения истёк. Проверьте ссылку или список ещё раз.')
        return item[2]

    async def api(self,d,auth):
        self.verify(auth)
        c=self.core
        ensure(float(c.db.get_kv('invite_pause','0'))<=time.time(),'Telegram попросил подождать. Повторите позже.')
        try:
            return await asyncio.wait_for(self.process(d,auth),9)
        except errors.FloodWaitError as exc:
            c.db.set_kv('invite_pause',str(time.time()+max(30,exc.seconds)))
            raise PolicyError('Telegram ограничил запросы. Проверьте список позже.') from None
        except BAD_LINK:
            raise PolicyError('Приглашение истекло или отозвано.') from None
        except DENIED:
            raise PolicyError('Доступ закрыт. Проверьте членство в Telegram.') from None
        except (ValueError,TimeoutError):
            raise PolicyError('Не удалось подтвердить доступ. Проверьте список своих чатов.') from None

    async def preview(self,client,token,key):
        try:
            check=await client(functions.messages.CheckChatInviteRequest(token))
        except BAD_LINK:
            self.db.execute("UPDATE sf_invites SET state='revoked' WHERE key=?",(key,))
            raise
        if isinstance(check,types.ChatInviteAlready):
            ensure(self.core.reader._eligible_chat(check.chat),'Источник закрыт или ограничивает копирование.')
            return 'add',check.chat.title,utils.get_peer_id(check.chat)
        ensure(isinstance(check,types.ChatInvite) and not any(getattr(check,f,None)
              for f in ('scam','fake','subscription_pricing','subscription_form_id','bot_verification')),
              'Платный, временный или неподтверждённый доступ. Откройте Telegram.')
        return 'request' if check.request_needed else 'join',check.title,0

    async def add(self,ident,auth):
        self.verify(auth)
        ensure(ident<0 and ident!=self.core.s.bot_chat_id)
        await self.core.setup({'action':'add','id':ident},reauthorize=lambda:self.verify(auth))
        self.core.outbox.event('source','Источник добавлен из чатов владельца')
        return dict(result='added')

    async def process(self,d,auth):
        c=self.core
        client=c.reader.client
        op=d.get('action')
        if op=='list' and set(d)=={'action'}:
            rows=await c.reader.list_source_dialogs()
            self.verify(auth)
            return dict(pending=self.pending(),dialogs=[
                dict(title=x['title'],kind=x['kind'],ticket=self.ticket(auth,('list',x['chat_id'])))
                for x in [r for r in rows if r['chat_id']!=c.s.bot_chat_id][:400]])
        if op=='check' and set(d)=={'action','link'}:
            m=INVITE.fullmatch(d['link'].strip()) if isinstance(d['link'],str) else None
            ensure(m,'Нужна полная ссылка вида https://t.me/+… или https://t.me/joinchat/…')
            raw=m[1]
            key=hashlib.sha256(raw.encode()).hexdigest()
            what,title,ident=await self.preview(client,raw,key)
            self.verify(auth)
            if what=='add' and any(x.chat_id==ident for x in c.s.sources):
                self.db.execute('DELETE FROM sf_invites WHERE key=?',(key,))
                return dict(result='exists',title=title)
            pending=self.db.execute('SELECT state FROM sf_invites WHERE key=?',(key,)).fetchone()
            if what!='add' and pending:
                return dict(result=pending[0],title=title)
            return dict(result=what,title=title,ticket=self.ticket(auth,('link',raw,key,what,title,ident)))
        ensure(op=='confirm' and set(d)=={'action','ticket','consent'})
        item=self.consume(d,auth)
        if item[0]=='list':
            ensure(d['consent']=='add')
            return await self.add(item[1],auth)
        _,raw,key,what,title,ident=item
        ensure(d['consent']==what,'Требуется подтверждение выбранного действия.')
        ensure(await self.preview(client,raw,key)==(what,title,ident),'Условия изменились. Проверьте приглашение снова.')
        self.verify(auth)
        ensure(client is c.reader.client)
        if what!='add':
            ensure(not self.db.execute('SELECT 1 FROM sf_invites WHERE key=?',(key,)).fetchone(),
                   'Заявка уже обрабатывалась. Проверьте свои чаты.')
            # Durable intent first. Even a timeout or crash cannot auto-repeat an import.
            self.record(key,title,'unknown')
            try:
                await client(functions.messages.ImportChatInviteRequest(raw))
            except errors.InviteRequestSentError:
                self.record(key,title,'pending')
                return dict(result='pending')
            except errors.UserAlreadyParticipantError:
                pass
            except BAD_LINK:
                self.record(key,title,'revoked')
                raise
            except (errors.FloodWaitError,*DENIED):
                self.db.execute('DELETE FROM sf_invites WHERE key=?',(key,))
                raise
            kind,actual,ident=await self.preview(client,raw,key)
            ensure(kind=='add' and actual==title,'Вступление пока не подтверждено. Проверьте список чатов.')
        result=await self.add(ident,auth)
        self.db.execute('DELETE FROM sf_invites WHERE key=?',(key,))
        return result

    async def recheck(self):
        c=self.core
        r=c.reader
        now=time.monotonic()
        if not online(c) or now<self.next_check:
            return
        self.next_check=now+600
        for src in list(r._sources().values()):
            if src.id in r.problems:
                continue
            try:
                await r.verify_source(src)
            except errors.FloodWaitError as exc:
                self.next_check=now+max(600,exc.seconds)
                break
            except (*DENIED,PermissionError):
                r.problems.add(src.id)
                c.outbox.stop('Источник потерял доступ. Проверьте права.')
            except Exception:
                break
