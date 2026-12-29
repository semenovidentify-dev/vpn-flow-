"""One local service, separate desktop and Telegram surfaces. Owner-authorized, isolated response queue."""
from __future__ import annotations
import asyncio
import datetime
import json
import logging
from pathlib import Path
import re
import sys
import time
import uuid
from urllib.parse import urlsplit
from aiohttp import web
from control import Access, sign
from upgrade import check_state

if not getattr(sys, 'frozen', False):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'sales-flow-rc2'))
from sf.botapi import BotService, BotApiError, BotApiRejected
from sf.config import Secrets, SettingsManager, Source
from sf.engine import Engine, render_card
from mobile import MobileStore, mobile_api
from sf.tgclient import TelegramService
from outbox import Outbox, PolicyError, restricted
from membership import Membership, DENIED
from works import Library

LOCAL, MINI = 47824, 47825
UI = Path(__file__).resolve().parent / "ui"
log = logging.getLogger('salesflow.windows')
MAINTENANCE_INTERVAL = 60
MAINTENANCE_RETRY = 5


class Problem(Exception):
    pass


class Reader(TelegramService):
    device_name, platform = 'Sales Flow PC', 'Windows'
    connection_retries = 2
    flood_sleep_threshold = 0
    request_retries = 0
    raise_last_call_error = True
    stable_reset_s = 60
    terminal_api_errors = ('ApiIdInvalidError','ApiIdPublishedFloodError')

    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.sync_lock = asyncio.Lock()
        self.locks = {}
        self.problems = set()
        self.truncated = set()
        self.active = lambda: True
        self.live_ready = asyncio.Event()
        self.live_ready.set()
        self.restore_generation = 0

    def lock_for(self, src):
        return self.locks.setdefault(src.id, asyncio.Lock())

    def defer_live(self):
        # Called synchronously before reconnect/resume schedules catch-up.
        self.restore_generation += 1
        self.live_ready.clear()

    async def _session(self):
        self.defer_live()
        try:
            await super()._session()
        finally:
            self.live_ready.clear()

    async def _cancel_live_tasks(self):
        tasks = [t for t in self._tasks if t is not asyncio.current_task() and not t.done()]
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    async def _drop_client(self):
        self.live_ready.clear()
        await self._cancel_live_tasks()
        try:
            await super()._drop_client()
        finally:
            await self._cancel_live_tasks()

    async def _safe_handle(self, m, src, received):
        # A live message must never move the cursor beyond not-yet-restored history.
        if not self.active():
            return
        while self.active():
            await self.live_ready.wait()
            async with self.lock_for(src):
                if not self.live_ready.is_set():
                    continue
                if (self.active() and self.state == 'online' and src.id not in self.problems
                        and self._sources().get(src.chat_id) is src):
                    try:
                        incoming = await self._to_incoming(m,src,received)
                        if incoming is not None:
                            await self.on_message(incoming)
                    except Exception as exc:
                        # Do not let a later live message jump past this failed one.
                        if isinstance(exc,(*DENIED,PermissionError)) and hasattr(self,'lost'):
                            self.lost()
                        self.problems.add(src.id)
                        log.warning('live source needs restoration: %s',type(exc).__name__)
                return

    @staticmethod
    def _eligible_chat(entity):
        return TelegramService._eligible_chat(entity) and not any(
            getattr(entity,k,None) for k in ('restricted','scam','fake'))

    async def verify_source(self,src):
        from telethon import utils
        if hasattr(self.client,'get_entity'):
            entity=await self.client.get_entity(src.chat_id)
            if not self._eligible_chat(entity) or utils.get_peer_id(entity)!=src.chat_id:
                raise PermissionError()

    async def _to_incoming(self,m,src,received):
        chat=m.chat or await m.get_chat()
        from telethon import types
        if chat is None or isinstance(chat,(types.ChannelForbidden,types.ChatForbidden)) or any(getattr(chat,k,None) for k in
            ('left','kicked','deactivated','migrated_to','noforwards','restricted','scam','fake')):
            raise PermissionError()
        inc=await super()._to_incoming(m,src,received)
        if inc:
            inc.restricted_reply=restricted(m)
        return inc

    async def _restore(self, src, last):
        async with self.lock_for(src):
            if not self.active() or self._sources().get(src.chat_id) is not src:
                return
            await self.verify_source(src)
            if last is None:
                rows = await self.client.get_messages(src.chat_id, limit=1)
                self.set_progress(src.chat_id, rows[0].id if rows else 0)
                return
            # Read newest-first to avoid losing the newest jobs after a long outage.
            # Persist oldest-first. An interruption can then be resumed from the cursor.
            messages = []
            cutoff = time.time() - 12 * 3600
            async for msg in self.client.iter_messages(src.chat_id, min_id=last, limit=1001):
                if not self.active():
                    return
                if msg.date and msg.date.timestamp() < cutoff:
                    self.truncated.add(src.id)
                    break
                if len(messages) == 1000:
                    self.truncated.add(src.id)
                    break
                messages.append(msg)
            for msg in reversed(messages):
                if not self.active() or self._sources().get(src.chat_id) is not src:
                    return
                if (msg.message or '').strip() and (msg.post or not msg.out):
                    incoming = await self._to_incoming(msg, src, time.time())
                    if incoming is not None:
                        if hasattr(incoming,'__dict__'):
                            incoming.restored=True
                        if await self.on_message(incoming) == 'not_running':
                            return
                        continue
                self.set_progress(src.chat_id, msg.id)

    async def catch_up(self, only=None):
        self.defer_live()
        generation = self.restore_generation
        try:
            async with self.sync_lock:
                if self.state != 'online' or not self.active():
                    return
                snapshot = [(s,self.get_progress(s.chat_id)) for s in self._sources().values()
                            if only is None or s.id in only]
                for src,last in snapshot:
                    try:
                        await self._restore(src, last)
                        self.problems.discard(src.id)
                    except (*DENIED, PermissionError):
                        if src.id not in self.problems and hasattr(self,'lost'):
                            self.lost()
                        self.problems.add(src.id)
                    except Exception:
                        self.problems.add(src.id)
        finally:
            if generation == self.restore_generation and self.state == 'online':
                self.live_ready.set()

    async def retry_pending(self):
        # Retry only previously failed restorations, never poll all channels for content.
        if self.problems and self.active() and self.state == 'online' and not self.sync_lock.locked():
            await self.catch_up(set(self.problems))


class Notifications(BotService):
    def __init__(self, core):
        self.core = core
        super().__init__(lambda: core.vault.get('bot'), lambda: core.s, lambda: core.s.owner_user_id, None)
        self.issue = ''
        self.since = 0

    async def check(self, token):
        if not re.fullmatch(r'[0-9]{5,15}:[A-Za-z0-9_-]{25,100}', token):
            raise Problem('Проверьте токен из BotFather.')
        name = await self.validate(token)
        if (await self.call('getWebhookInfo', token=token)).get('url'):
            raise Problem('Этот бот уже подключён к другому сервису через webhook. Выберите отдельного бота.')
        return name

    async def run(self):
        wait = 3
        while True:
            self._wake.clear()
            terminal = False
            token = self.get_token()
            if not token:
                await self._wake.wait()
                continue
            try:
                self.username = await self.check(token)
                self.since = int(time.time()) - 30
                self.online, self.issue = True, ''
                self.core.notify_wake.set()
                while token == self.get_token():
                    offset = int(self.core.db.get_kv('bot_offset','0'))
                    batch = await self.call('getUpdates', dict(offset=offset, timeout=30,
                                             allowed_updates=['message']), timeout=45)
                    wait = 3
                    for update in batch:
                        if update['update_id'] < offset:
                            continue
                        await self.process(update.get('message') or {})
                        offset = update['update_id'] + 1
                        self.core.db.set_kv('bot_offset', str(offset))
            except Problem as e:
                self.issue = str(e)
                terminal = True
            except BotApiError as e:
                if 'unauthorized' in str(e).lower() or str(e).lower()=='not found':
                    self.issue = 'Telegram отклонил токен. Обновите токен бота в настройках.'
                    terminal = True
                elif 'conflict' in str(e).lower() or 'other getupdates' in str(e).lower():
                    self.issue = 'Бот занят. Остановите службу Sales Flow на Android.'
                    wait = 60
                else:
                    self.issue = 'Нет связи с ботом. Проверьте сеть и токен.'
            except Exception:
                self.issue = 'Переподключаю бота.'
            finally:
                self.online = False
            if terminal:
                # Invalid credentials/webhook need explicit correction, not endless retries.
                await self._wake.wait()
                wait = 3
                continue
            try:
                await asyncio.wait_for(self._wake.wait(), wait)
            except TimeoutError:
                wait = min(wait * 2, 60)

    async def process(self, msg):
        owner = self.get_owner_id()
        if (not owner or (msg.get('from') or {}).get('id') != owner or msg.get('sender_chat')
                or msg.get('forward_origin') or msg.get('via_bot')
                or not max(self.since, time.time()-120) <= msg.get('date', 0) <= time.time()+15):
            return
        chat = msg.get('chat') or {}
        cmd, _, target = (msg.get('text') or '').strip().lower().partition('@')
        if target and target != self.username.lower():
            return
        if chat.get('type') in ('group', 'supergroup') and cmd == '/start':
            if self.core.s.bot_chat_id:
                return
            self.chats[chat['id']] = dict(id=chat['id'], title=chat.get('title','Группа'))
            reply = 'Группа найдена. Выберите её в Sales Flow на компьютере.'
        elif chat.get('type') == 'private' and chat.get('id') == owner and cmd in (
                '/start','/status','/pause','/resume'):
            try:
                if cmd in ('/pause','/resume'):
                    self.core.set_running(cmd == '/resume')
                state = self.core.state(True)
                reply = (state['label'] + '\nСегодня найдено заказов — ' + str(state['today']) +
                         '\n/status — состояние\n/pause — пауза\n/resume — запустить')
            except Problem as e:
                reply = str(e)
        else:
            return
        try:
            await self.call('sendMessage', {'chat_id':chat['id'], 'text':reply})
        except BotApiError:
            self.issue = 'Бот не смог отправить ответ. Проверьте его права.'


class Search(Engine):
    """Durable, at-most-once on ambiguous outcomes. The bot API has no idempotency key."""
    PREFIX = 'pc_notify:'

    def _marker(self, lead_id):
        return self.store.get_kv(self.PREFIX+str(lead_id))

    def _set_marker(self, lead_id, value):
        self.store.set_kv(self.PREFIX+str(lead_id),value)

    def _clear_marker(self, lead_id):
        with self.store.lock:
            self.store.db.execute('DELETE FROM kv WHERE key=?',(self.PREFIX+str(lead_id),))

    def _retry(self, lead_id, tries, error, retry_after=0):
        self.store.update_lead(lead_id,notify_tries=tries)
        self.store.log_event('notify_error',type(error).__name__)
        # Exponential delay capped at five minutes; honor Telegram's flood-wait.
        delay=max(min(300,15*2**min(tries-1,5)),retry_after or 0)
        self._set_marker(lead_id,'retry:'+str(self.clock()+delay))

    async def recover(self):
        # If the service died after sending but before recording a reply, never
        # replay the ambiguous send. Keep the lead and tell the owner to check.
        with self.store.lock:
            self.store.db.execute("UPDATE kv SET value='uncertain' WHERE key LIKE 'pc_notify:%' AND value='inflight'")
            # Earlier releases did not distinguish rejected sends from lost replies.
            self.store.db.execute("""INSERT OR IGNORE INTO kv(key,value)
                SELECT 'pc_notify:'||id,'uncertain' FROM leads
                WHERE status='notified' AND notified_at IS NULL AND notify_tries>0""")
        await super().recover()

    async def flush_notifications(self):
        if not self.running or not self.notifier.online:
            return
        with self.store.lock:
            rows=self.store.db.execute("""SELECT leads.id FROM leads
                LEFT JOIN kv ON kv.key='pc_notify:'||leads.id
                WHERE leads.status='notified' AND leads.notified_at IS NULL AND
                (kv.value IS NULL OR (kv.value LIKE 'retry:%' AND CAST(substr(kv.value,7) AS REAL)<=?))
                ORDER BY leads.id LIMIT 20""",(self.clock(),)).fetchall()
        for row in rows:
            await self._card(row['id'],False)

    async def _card(self, lead_id, buttons, note=''):
        # Offline cards stay durable in SQLite; don't burn retries or block ingestion.
        if not self.running or not self.notifier.online or lead_id in self.inflight:
            return
        lead=self.store.get_lead(lead_id)
        if not lead or lead.get('notified_at'):
            return
        marker=self._marker(lead_id)
        if marker in ('inflight','uncertain'):
            return
        if marker.startswith('retry:') and float(marker[6:])>self.clock():
            return
        tries=(lead.get('notify_tries') or 0)+1
        self.inflight.add(lead_id)
        try:
            try:
                # Group recipients may not be members of the private source.
                text=(render_card(lead,note or lead.get('note') or '',self.clock())
                      if re.fullmatch(r'https://t\.me/[A-Za-z][A-Za-z0-9_]{3,31}/[0-9]+',lead.get('link') or '')
                      else 'Новый заказ №'+str(lead_id)+'. Подробности доступны владельцу в Mini App.')
            except Exception as exc:
                self._retry(lead_id,tries,exc)
                return
            # Persist before the outbound request: even an abrupt kill is safe.
            self._set_marker(lead_id,'inflight')
            try:
                ref=await asyncio.wait_for(self.notifier.send_card(lead_id,text,False),15)
                self.store.update_lead(lead_id,notified_at=self.clock(),bot_msg_id=ref)
                self._clear_marker(lead_id)
            except BotApiRejected as exc:
                self._retry(lead_id,tries,exc,exc.retry_after)
            except asyncio.CancelledError:
                self._set_marker(lead_id,'uncertain')
                raise
            except Exception as exc:
                self.store.update_lead(lead_id,notify_tries=tries)
                self._set_marker(lead_id,'uncertain')
                self.store.log_event('notify_uncertain',type(exc).__name__)
        finally:
            self.inflight.discard(lead_id)


class Core:
    def __init__(self, home, key):
        check_state(home)
        self.home = home
        self.cfg, self.vault = SettingsManager(home), Secrets(home)
        self.s = self.cfg.settings
        self.s.mode, self.s.ai.enabled = 'search', False
        self.db = MobileStore(str(home / 'server.db'))
        self.access = Access(home / 'tickets.db', key)
        self.bot = Notifications(self)
        self.engine = Search(self.db, lambda:self.s, self.bot, None)
        self.engine.inflight = set()
        self.engine.running = self.s.running = bool(self.s.running and self.ready)
        self.jobs, self.setup_lock = set(), asyncio.Lock()
        self.notify_wake = asyncio.Event()
        self.maintenance_issue = ''
        self.outbox = Outbox(self)
        self.works = Library(self)
        self.members = Membership(self)
        self.reader = self.new_reader()
        self.mini_available = True
        self.last_test = 0.0
        self.db.db.execute('CREATE INDEX IF NOT EXISTS notification_time ON leads(notified_at)')
        self.db.db.execute('CREATE INDEX IF NOT EXISTS created_time ON leads(created_at)')

    @property
    def ready(self):
        return bool(self.s.owner_user_id and self.vault.get('bot') and self.s.bot_chat_id
                    and any(s.enabled for s in self.s.sources))

    def new_reader(self):
        try:
            pair = json.loads(self.vault.get('pair','null'))
            if not (isinstance(pair, list) and len(pair)==2 and type(pair[0]) is int and
                    0<pair[0]<2**31 and re.fullmatch('[a-fA-F0-9]{32}',pair[1])):
                pair = None
        except (ValueError,TypeError):
            pair = None
        r = Reader(self.home, pair, self.accept,
                   lambda: [s for s in self.s.sources if s.chat_id != self.s.bot_chat_id],
                   self.db.get_progress, self.db.set_progress, on_login=self.logged_in)
        r.lost = lambda: self.outbox.stop('Нет доступа к источнику')
        r.active = lambda: self.engine.running
        return r

    def logged_in(self, me):
        if self.s.owner_user_id and me.id != self.s.owner_user_id:
            raise Problem('Другой аккаунт')
        if getattr(me,'bot',False) or getattr(me,'deleted',False):
            raise Problem('Требуется личный аккаунт владельца')
        if self.s.owner_user_id != me.id or self.s.owner_username != (me.username or ''):
            self.persist(owner_user_id=me.id, owner_username=me.username or '')

    def persist(self, **fields):
        # No await while values are tentative. Keep the same Settings object and
        # the same unchanged Source instances used by the live reader.
        old = {k:getattr(self.s,k) for k in fields}
        try:
            for k,v in fields.items():
                setattr(self.s,k,v)
            self.cfg.save()
        except Exception:
            for k,v in old.items():
                setattr(self.s,k,v)
            raise

    async def accept(self, message):
        if any(s.enabled and s.id == message.source_id and s.chat_id == message.chat_id
               and s.chat_id != self.s.bot_chat_id for s in self.s.sources):
            return await self.outbox.accept(message)

    def reply_controls(self):
        profile=self.outbox.profile()
        counts={state:(n,last) for state,n,last in self.db.db.execute(
            "SELECT state,count(*),max(lead) FROM sf_reviews "
            "WHERE state IN ('draft','queued','sending') GROUP BY state")}
        drafts,last=counts.get('draft',(0,0))
        guard=''
        sources=[]
        # A stop with a delivery in progress must stay available in one tap.
        if drafts and profile['mode']=='draft' and not ('queued' in counts or 'sending' in counts):
            guard=f"{profile['rev']}.{drafts}.{last}"
            active=[x.id for x in self.s.sources if x.enabled]
            sources=sorted(set(profile['sources']) | (set(active) if len(active)==1 else set()))
        return dict(replyMode=profile['mode'],drafts=drafts,queued=counts.get('queued',(0,0))[0],
                    draftGuard=guard,protectedSources=sources)

    def verify_pause(self, data, source=False):
        controls=self.reply_controls()
        if source and data.get('id') not in controls['protectedSources']:
            return
        if controls['draftGuard'] and data.get('draftGuard')!=controls['draftGuard']:
            raise web.HTTPConflict()

    def state(self, mini):
        now = datetime.datetime.now()
        today = now.replace(hour=0,minute=0,second=0,microsecond=0).timestamp()
        s = self.s
        label = ('Завершите настройку' if not s.bot_chat_id else
                 'Добавьте источник' if not s.sources else
                 'Поиск на паузе' if not s.running else
                 'Восстанавливаем связь' if not self.bot.online or self.reader.state != 'online'
                 else 'Поиск работает')
        last = self.db.db.execute("SELECT MAX(notified_at) FROM leads").fetchone()[0]
        last_lead = self.db.db.execute(
            "SELECT MAX(created_at) FROM leads WHERE status NOT IN ('rejected','stale')"
        ).fetchone()[0]
        failed = self.db.db.execute(
            "SELECT COUNT(*) FROM leads WHERE notified_at IS NULL AND status='notified' AND notify_tries>0"
        ).fetchone()[0]
        hints = []
        if self.bot.issue:
            hints.append(self.bot.issue)
        if self.maintenance_issue:
            hints.append(self.maintenance_issue)
        if self.reader.error in ('ApiIdInvalidError','ApiIdPublishedFloodError'):
            hints.append('Telegram отклонил данные приложения. Проверьте API ID и API Hash.')
        elif self.reader.error == 'Problem':
            hints.append('Выбран другой аккаунт. Завершите этот сеанс Sales Flow PC в Telegram и войдите под исходным аккаунтом.')
        elif self.reader.state=='offline':
            hints.append('Нет связи с Telegram. Проверьте интернет на ПК. Сервер повторит подключение сам.')
        uncertain=self.db.db.execute("""SELECT COUNT(*) FROM leads JOIN kv ON kv.key='pc_notify:'||leads.id
            WHERE leads.status='notified' AND leads.notified_at IS NULL AND kv.value IN ('inflight','uncertain')""").fetchone()[0]
        uncertain=max(0,uncertain-len(self.engine.inflight))
        if uncertain:
            hints.append('Статус доставки неизвестен. Уведомлений — '+str(uncertain)+'. Проверьте группу. Повторной отправки не будет.')
        if failed>uncertain:
            hints.append('Есть недоставленные карточки ('+str(failed-uncertain)+'). Проверим связь и повторим автоматически.')
        elif not self.bot.online and not uncertain:
            queued = self.db.db.execute("SELECT COUNT(*) FROM leads WHERE notified_at IS NULL AND status='notified'").fetchone()[0]
            if queued:
                hints.append('Уведомления в очереди: '+str(queued)+'. Отправим при восстановлении связи.')
        if not mini and not self.mini_available:
            hints.append('Панель в Telegram временно недоступна. Закройте второй экземпляр приложения и перезапустите службу.')
        if mini and self.reader.state in ('need_login','need_password','qr_wait','no_api'):
            hints.append('Завершите вход в Telegram на компьютере.')
        data = dict(label=label, running=s.running, ready=self.ready,
                    today=self.db.counts(today)['found'], total=self.db.counts()['found'],
                    last=last, lastLead=last_lead, failed=failed,
                    sources=[dict(id=x.id,title=x.title,enabled=x.enabled,
                              warning=('Проверьте доступ к чату' if x.id in self.reader.problems else
                                       'Проверьте пропуски за пределами 12 часов или 1000 сообщений' if x.id in self.reader.truncated else ''))
                             for x in s.sources],
                    online=self.bot.online and self.reader.state=='online',
                    issue=' '.join(hints))
        data.update(self.reply_controls())
        if mini:
            data.update(revision=self.db.revision)
        if not mini:
            data.update(botOnline=self.bot.online,miniAvailable=self.mini_available,telegram=self.reader.state, username=s.owner_username, owner=bool(s.owner_user_id),
                        qr=self.reader.qr_rev if self.reader.qr_url else 0,
                        passwordError=self.reader.error.startswith('Неверный пароль'),
                        checkingPassword=bool(self.reader.state=='need_password' and
                            self.reader._pw_future is not None and self.reader._pw_future.done()),
                        bot=self.bot.username, botSaved=bool(self.vault.get('bot')),
                        menu=self.db.get_kv('menu_url'), group=s.bot_chat_title, groups=list(self.bot.chats.values()) if not s.bot_chat_id else [])
        return data

    def spawn(self, coro):
        job = asyncio.create_task(coro)
        self.jobs.add(job)
        def done(task):
            self.jobs.discard(task)
            if not task.cancelled() and task.exception() is not None:
                log.error('background worker ended: %s',type(task.exception()).__name__)
        job.add_done_callback(done)
        return job

    def request_restore(self):
        self.reader.defer_live()
        self.spawn(self.reader.catch_up())

    def check_workers(self):
        # Setup can deliberately replace a reader or bot while holding the setup lock.
        if not self.setup_lock.locked():
            for task in (self.reader_job,self.bot_job,self.maintenance_job,self.reply_job):
                if task.done():
                    raise RuntimeError('critical worker exited')

    def set_running(self, value):
        if type(value) is not bool:
            raise Problem('Выберите действие.')
        if value and not self.ready:
            raise Problem('Сначала подключите группу и включите хотя бы один источник.')
        old = self.s.running
        self.persist(running=value)
        self.engine.running = value
        if not value:
            self.outbox.stop('Поиск остановлен')
        if value and not old:
            self.request_restore()
            self.notify_wake.set()

    def switch(self, data, remove=False):
        source = next((s for s in self.s.sources if s.id == data.get('id')), None)
        if not source or (not remove and type(data.get('enabled')) is not bool):
            raise Problem('Источник недоступен. Обновите список.')
        enabled = source.enabled
        remaining = [s for s in self.s.sources if not remove or s is not source]
        if not remove:
            source.enabled = data['enabled']
        run = bool(self.s.running and self.s.owner_user_id and self.vault.get('bot')
                   and self.s.bot_chat_id and any(s.enabled for s in remaining))
        try:
            self.persist(sources=remaining, running=run)
        except Exception:
            source.enabled = enabled
            raise
        self.engine.running = run
        if remove or not source.enabled:
            if source.id in self.outbox.profile()['sources'] or not run:
                self.outbox.stop('Источник выключен')
        if remove:
            self.reader.problems.discard(source.id)
            self.reader.truncated.discard(source.id)
            self.reader.locks.pop(source.id,None)
        elif run and source.enabled and not enabled:
            self.request_restore()

    async def configure_menu(self, url):
        if not self.bot.online or not self.s.owner_user_id:
            raise Problem('Подключите бота и отправьте ему /start в личном чате.')
        if url:
            try:
                parsed=urlsplit(url)
                valid=(parsed.scheme=='https' and parsed.path in ('','/') and not parsed.query
                       and not parsed.fragment and re.fullmatch(r'(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}',
                                                               parsed.netloc.lower()))
            except ValueError:
                valid=False
            if not valid:
                raise Problem('Нужен собственный HTTPS-адрес панели без пути, параметров и порта.')
            url='https://'+parsed.netloc.lower()+'/'
            button={'type':'web_app','text':'Sales Flow','web_app':{'url':url}}
        else:
            button={'type':'default'}
        await self.bot.call('setChatMenuButton',{'chat_id':self.s.owner_user_id,'menu_button':button})
        self.db.set_kv('menu_url',url)
        self.access.revoke_mini()
        self.outbox.stop('Адрес панели изменён')

    async def setup(self, d, reauthorize=None):
        action = d.get('action')
        s, r = self.s, self.reader
        if action == 'pair' and (not s.owner_user_id or not r.api or r.error in Reader.terminal_api_errors):
            ident, secret = str(d.get('id','')).strip(), str(d.get('hash','')).strip()
            if not (re.fullmatch(r'[0-9]{1,10}',ident) and 0 < int(ident) < 2**31
                    and re.fullmatch(r'[0-9a-fA-F]{32}',secret)):
                raise Problem('Нужны числовой API ID и API Hash из 32 символов с my.telegram.org.')
            self.reader_job.cancel()
            await asyncio.gather(self.reader_job,return_exceptions=True)
            if s.owner_user_id and r.api and r.error not in Reader.terminal_api_errors:
                self.reader_job = self.spawn(r.run())
                raise Problem('Вход уже выполнен.')
            try:
                self.vault.set('pair',json.dumps([int(ident),secret]))
            except Exception:
                # Preserve the last working pair and replace the cancelled worker.
                self.reader = self.new_reader()
                self.reader_job = self.spawn(self.reader.run())
                raise
            self.reader = self.new_reader()
            self.reader_job = self.spawn(self.reader.run())
            self.reader.start_login()
        elif action == 'qr' and r.state == 'need_login':
            r.start_login()
        elif action == 'password' and r.state == 'need_password' and d.get('password'):
            if r._pw_future is None or r._pw_future.done():
                raise Problem('Пароль уже проверяется. Дождитесь ответа Telegram.')
            if not isinstance(d['password'],str):
                raise Problem('Введите облачный пароль Telegram.')
            r.error=''
            r.submit_password(d['password'])
        elif action == 'bot' and r.state == 'online':
            token = str(d.get('token','')).strip()
            name = await self.bot.check(token)
            if reauthorize:
                reauthorize()
            old = self.vault.get('bot')
            if old and old.split(':')[0] != token.split(':')[0]:
                raise Problem('Для замены нужен токен того же бота.')
            self.bot_job.cancel()
            await asyncio.gather(self.bot_job,return_exceptions=True)
            try:
                self.vault.set('bot',token)
            except Exception:
                self.bot_job = self.spawn(self.bot.run())
                raise
            self.access.revoke_mini()
            self.outbox.stop('Данные подключения изменены')
            self.bot.username = name
            self.bot_job = self.spawn(self.bot.run())
        elif action == 'group' and not s.bot_chat_id and self.bot.online:
            chat = self.bot.chats.get(d.get('id'))
            if not chat or any(x.chat_id == chat['id'] for x in s.sources):
                raise Problem('Отправьте /start в группе уведомлений от своего имени.')
            await self.bot.call('sendMessage',dict(chat_id=chat['id'],
                                text='Sales Flow для Windows подключён. Сюда будут приходить заказы.'))
            self.persist(bot_chat_id=chat['id'],bot_chat_title=chat['title'])
        elif action == 'test' and s.bot_chat_id:
            if not self.bot.online:
                raise Problem('Бот ещё не подключился. Повторите проверку, когда появится связь.')
            if self.last_test and time.monotonic() - self.last_test < 10:
                raise Problem('Подождите 10 секунд перед повторной проверкой.')
            self.last_test=time.monotonic()
            await self.bot.call('sendMessage',dict(chat_id=s.bot_chat_id,
                text='Sales Flow · Проверка связи. Бот может отправлять уведомления в эту группу.'))
        elif action == 'list' and s.bot_chat_id:
            dialogs=await r.list_source_dialogs()
            if reauthorize:
                reauthorize()
            return {'dialogs':[x for x in dialogs if x['chat_id'] != s.bot_chat_id]}
        elif action == 'add' and s.bot_chat_id:
            ident=d.get('id')
            if type(ident) is not int or ident >= 0 or ident == s.bot_chat_id:
                raise Problem('Выберите группу или канал из списка.')
            try:
                info=await r.add_dialog_source(ident)
            except ValueError:
                raise Problem('Группа недоступна, уже добавлена или защищена от копирования.')
            if reauthorize:
                reauthorize()
            new_source=Source(id=uuid.uuid4().hex,title=info['title'],chat_id=ident)
            self.persist(sources=s.sources+[new_source])
            if self.s.running:
                self.request_restore()
        elif action=='menu' and s.bot_chat_id and isinstance(d.get('url'),str):
            if d['url'] and not self.mini_available:
                raise Problem('Панель в Telegram пока недоступна. Проверьте подключение на компьютере.')
            await self.configure_menu(d['url'].strip())
        elif action == 'remove':
            self.verify_pause(d,source=True)
            self.switch(d,remove=True)
        else:
            raise Problem('Проверьте подключение и повторите действие.')
        return self.state(False)

    async def maintenance(self):
        recovered = False
        delay = MAINTENANCE_RETRY
        while True:
            self.notify_wake.clear()
            try:
                self.works.expire()
                if not recovered:
                    await self.engine.recover()
                    recovered = True
                if self.engine.running:
                    await self.reader.retry_pending()
                    await self.members.recheck()
                    if self.bot.online:
                        await self.engine.flush_notifications()
                self.maintenance_issue = ''
                delay = MAINTENANCE_INTERVAL
            except Exception as exc:
                log.warning('queue maintenance interrupted: %s',type(exc).__name__)
                self.maintenance_issue = 'Восстанавливаем очередь уведомлений. Повторим автоматически.'
                delay = min(max(MAINTENANCE_RETRY,delay*2),MAINTENANCE_INTERVAL)
            try:
                await asyncio.wait_for(self.notify_wake.wait(),delay)
            except TimeoutError:
                pass

    def start(self):
        self.reader_job = self.spawn(self.reader.run())
        self.bot_job = self.spawn(self.bot.run())
        self.maintenance_job = self.spawn(self.maintenance())
        self.reply_job = self.spawn(self.outbox.worker())

    async def close(self):
        jobs = list(self.jobs | self.reader._tasks)
        for job in jobs:
            job.cancel()
        await asyncio.gather(*jobs,return_exceptions=True)
        if self.bot._session:
            await self.bot._session.close()
        self.members.close()
        self.access.db.close()
        self.db.close()


def strict_json(data):
    def pairs(values):
        obj=dict(values)
        if len(obj)!=len(values):
            raise ValueError('duplicate field')
        return obj
    def invalid(_):
        raise ValueError('invalid number')
    return json.loads(data,object_pairs_hook=pairs,parse_constant=invalid)


def panel(core, mini=False, port=LOCAL):
    @web.middleware
    async def guard(req, handler):
        authority = '127.0.0.1:' + str(port)
        if len(req.headers.getall('Authorization',[]))>1 or len(req.headers.getall('Origin',[]))>1:
            return web.Response(status=400)
        if mini and req.path.startswith('/api/'):
            # No CORS. A published tunnel can terminate TLS and rewrite Host.
            # When the desktop has pinned a menu, compare browser Origin to that URL.
            origin=req.headers.get('Origin')
            pinned=core.db.get_kv('menu_url').rstrip('/')
            if req.headers.get('Sec-Fetch-Site') not in (None,'same-origin'):
                return web.Response(status=403)
            if origin and pinned and origin!=pinned:
                return web.Response(status=403)
            if req.headers.get('Content-Encoding','identity')!='identity':
                return web.Response(status=415)
        if not mini and (req.host != authority or req.headers.get('Origin', 'http://'+authority) != 'http://'+authority
                         or req.headers.get('Sec-Fetch-Site') not in (None, 'none','same-origin')):
            return web.Response(status=403)
        if req.path.startswith('/api/') and req.path != '/api/auth':
            if not core.access.valid(req.headers.get('Authorization',''),mini,core.s.owner_user_id):
                return web.json_response({'error':'Сеанс завершён. Откройте панель заново.'},status=401)
        try:
            resp = await handler(req)
        except web.HTTPException as e:
            resp = web.json_response({'error':'Проверьте выбранное действие.'},status=e.status)
        except (Problem,PolicyError) as e:
            resp = web.json_response({'error':str(e)},status=400)
        except BotApiError as e:
            error=str(e).lower()
            reason=('Telegram отклонил токен. Скопируйте его ещё раз в BotFather.' if 'unauthorized' in error
                    or 'not found' == error else 'Бот не может писать в группу. Проверьте его права.'
                    if any(w in error for w in ('forbidden','not enough rights','chat not found'))
                    else 'Не удалось связаться с ботом. Проверьте доступ к Telegram с компьютера.')
            resp = web.json_response({'error':reason},status=502)
        except Exception:
            resp = web.json_response({'error':'Не удалось выполнить действие. Проверьте подключение.'},status=503)
        extra = ' https://telegram.org/js/telegram-web-app.js' if mini else ''
        frames = 'https://web.telegram.org https://webk.telegram.org https://webz.telegram.org' if mini else "'none'"
        resp.headers.update({'Cache-Control':'no-store', 'Referrer-Policy':'no-referrer',
            'X-Content-Type-Options':'nosniff',
            'Content-Security-Policy':"default-src 'none'; script-src 'self'"+extra+
                  "; style-src 'self'; connect-src 'self'; img-src 'self' blob:; base-uri 'none'; form-action 'none'; frame-ancestors "+frames})
        return resp

    extra_files = {'business.mjs':'application/javascript','works.mjs':'application/javascript','workview.mjs':'application/javascript','flow.mjs':'application/javascript','app.mjs': 'application/javascript', 'ui.mjs': 'application/javascript', 'data.mjs': 'application/javascript', 'rules.mjs': 'application/javascript', 'motion.mjs': 'application/javascript', 'contacts.mjs': 'application/javascript'} if mini else {}
    assets = UI / "mini" if mini else UI

    async def static(req):
        name=req.path.strip('/') or 'index.html'
        if name == 'index.html':
            content=(assets/name).read_text('utf-8')
            script='<script src="https://telegram.org/js/telegram-web-app.js"></script>' if mini else ''
            return web.Response(text=content.replace('<!--bridge-->',script).replace('PANEL_KIND','mini' if mini else 'pc'),
                                content_type='text/html')
        kind={'app.js':'application/javascript','style.css':'text/css','icon.svg':'image/svg+xml'}
        kind.update(extra_files)
        if name=='favicon.ico':
            name='icon.svg'
        return web.Response(body=(assets/name).read_bytes(), content_type=kind[name])

    async def proof(req):
        return web.Response(text=sign(core.access.key,'server:'+req.match_info['nonce']))

    views=('orders','journal','dashboard','mark','item','preview','outbox','membership','works','works/part')

    async def api(req):
        name=req.path[5:]
        def recheck():
            if not core.access.valid(req.headers.get('Authorization',''),mini,core.s.owner_user_id):
                raise web.HTTPUnauthorized()
        if mini and name=='works/part':
            return await core.works.part(req,recheck)
        if name=='qr':
            return web.Response(body=core.reader.qr_svg() or b'', content_type='image/svg+xml')
        if req.method=='POST':
            if req.content_type!='application/json' or (req.charset or 'utf-8').lower() not in ('utf-8','utf8'):
                raise web.HTTPUnsupportedMediaType()
            try:
                d=await req.json(loads=strict_json)
            except (ValueError,RecursionError):
                raise web.HTTPBadRequest()
            if not isinstance(d,dict):
                raise web.HTTPBadRequest()
            # Reading a request body yields to the event loop. Recheck a revoked
            # or expired session immediately before using the parsed action.
            if name!='auth' and not core.access.valid(req.headers.get('Authorization',''),mini,core.s.owner_user_id):
                raise web.HTTPUnauthorized()
            if name=='auth':
                token=core.access.begin(d.get('value'),mini,core.vault.get('bot'),core.s.owner_user_id)
                if not token:
                    return web.json_response({'error':'Откройте панель заново из меню бота.' if mini
                                            else 'Откройте Sales Flow ярлыком на рабочем столе.'},status=401)
                return web.json_response({'token':token})
            if mini and name=='membership':
                async with core.setup_lock:
                    recheck()
                    return web.json_response(await core.members.api(d,req.headers.get('Authorization','')))
            if mini and name=='works':
                return await core.works.api(d,recheck)
            if mini and name=='outbox':
                return web.json_response(core.outbox.api(d))
            if mini and name in views:
                return web.json_response(mobile_api(core,name,d))
            if name=='setup':
                async with core.setup_lock:
                    recheck()
                    return web.json_response(await core.setup(d,reauthorize=recheck))
            if name=='run':
                if 'previous' in d and d['previous'] is not core.s.running:
                    raise web.HTTPConflict()
                if d.get('running') is False:
                    core.verify_pause(d)
                core.set_running(d.get('running'))
            if name=='source':
                if 'previous' in d and not any(
                        x.id==d.get('id') and x.enabled is d['previous'] for x in core.s.sources):
                    raise web.HTTPConflict()
                if d.get('enabled') is False:
                    core.verify_pause(d,source=True)
                core.switch(d)
        return web.json_response(core.state(mini))

    app=web.Application(client_max_size=24*1024,middlewares=[guard],handler_args={'auto_decompress':False})
    scripts = ['/'+n for n in extra_files] if mini else ['/app.js']
    for route in ['/', '/style.css','/icon.svg','/favicon.ico'] + scripts:
        app.router.add_get(route,static)
    app.router.add_get('/api/state',api)
    if mini:
        for name in views:
            app.router.add_post('/api/'+name,api)
    for endpoint in ['auth','run','source']:
        app.router.add_post('/api/'+endpoint,api)
    if not mini:
        app.router.add_post('/api/setup',api)
        app.router.add_get('/api/qr',api)
        app.router.add_get('/proof/{nonce:[0-9a-f]{48}}',proof)
    return app


async def serve(home, key, stop):
    core=Core(home,key)
    runners=[]
    try:
        for port in (LOCAL,MINI):
            runner=web.AppRunner(panel(core,port==MINI,port),access_log=None,shutdown_timeout=3)
            await runner.setup()
            runners.append(runner)
            try:
                await web.TCPSite(runner,'127.0.0.1',port).start()
            except OSError:
                if port == LOCAL:
                    raise
                core.mini_available = False
        core.start()
        while not stop.is_set():
            core.check_workers()
            await asyncio.sleep(.25)
    finally:
        for runner in runners:
            await runner.cleanup()
        await core.close()
