"""Personal Telegram account over MTProto (Telethon): QR login, live updates,
catch-up after offline periods, resolving/joining channels, sending replies.

NOT exercised by automated tests (needs a real account) — see docs/E2E_TEST.md and
docs/KNOWN_UNVERIFIED.md. Written against Telethon 1.x documented API.
"""
from __future__ import annotations

import asyncio
import io
import logging
import os
import re
import time
from pathlib import Path

from .models import Contact, FloodWait, Incoming, NotSent, UnknownOutcome

log = logging.getLogger("sf.tg")

CATCHUP_LIMIT = 100
CATCHUP_BATCHES = 10
MAX_LIVE_TASKS = 32
WATCHDOG_S = 45          # keep-alive/health check, NOT a content poll
WATCHDOG_FAILS_TO_RESET = 3


class TelegramService:
    def __init__(self, home: Path, api, on_message, get_sources, get_progress, set_progress,
                 on_login=None, on_problem=None, get_recovery=None, set_recovery=None,
                 is_running=None):
        self.home, self.api = home, api
        self.on_message, self.get_sources = on_message, get_sources
        self.get_progress, self.set_progress = get_progress, set_progress
        self.on_login, self.on_problem = on_login, on_problem
        self.get_recovery = get_recovery or get_progress
        self.set_recovery = set_recovery or set_progress
        self.is_running = is_running or (lambda: True)
        self._catchup_lock = asyncio.Lock()
        self._catchup_pending = False
        self.client = None
        self.state = "no_api" if api is None else "starting"
        self._api_set = asyncio.Event()
        if api is not None:
            self._api_set.set()
        self.error = ""
        self.me = None
        self.qr_url = ""
        self.qr_rev = 0
        self._login_wanted = asyncio.Event()
        self._pw_future: asyncio.Future | None = None
        self._tasks: set[asyncio.Task] = set()
        self._live_tasks: set[asyncio.Task] = set()
        self._was_ok = True

    # ------------------------------------------------------------------ public
    def set_api(self, api) -> None:
        """Keys entered in the UI when the build has none."""
        self.api, self.state = api, "starting"
        self._api_set.set()

    def start_login(self) -> None:
        self.error = ""
        self._login_wanted.set()

    def submit_password(self, pw: str) -> None:
        if self._pw_future and not self._pw_future.done():
            self._pw_future.set_result(pw)

    async def logout(self) -> None:
        if self.client:
            try:
                await self.client.log_out()
            except Exception as e:
                log.warning("logout failed: %s", type(e).__name__)
        self.me = None
        self.state = "need_login"
        await self._drop_client()

    def qr_svg(self) -> bytes | None:
        if not self.qr_url:
            return None
        import segno

        buf = io.BytesIO()
        segno.make(self.qr_url, error="m").save(buf, kind="svg", scale=6, border=2,
                                                 dark="#1d1d1f", light="#ffffff")
        return buf.getvalue()

    async def run(self) -> None:
        """Supervisor: reconnect forever with backoff. Cancel to stop."""
        delay = 3
        while True:
            if self.api is None:
                self.state = "no_api"
                await self._api_set.wait()
            try:
                await self._session()
                delay = 3
            except asyncio.CancelledError:
                await self._drop_client()
                raise
            except Exception as e:
                self.error = type(e).__name__
                log.warning("telegram session ended: %s", self.error)
            self._set_offline()
            await self._drop_client()
            await asyncio.sleep(delay)
            delay = min(delay * 2, 60)

    # ------------------------------------------------------------------ session
    async def _session(self) -> None:
        from telethon import TelegramClient, events

        api_id, api_hash = self.api
        session = str(self.home / "telegram")
        self.client = TelegramClient(
            session, api_id, api_hash, device_model="Mac mini", system_version="macOS",
            app_version="Sales Flow", lang_code="ru", system_lang_code="ru",
            connection_retries=-1, retry_delay=3, auto_reconnect=True)
        self.state = "connecting"
        await self.client.connect()
        for suffix in (".session", ".session-journal"):
            p = Path(session + suffix)
            if p.exists():
                os.chmod(p, 0o600)

        if not await self.client.is_user_authorized():
            await self._login_flow()
        self.me = await self.client.get_me()
        if self.on_login:
            self.on_login(self.me)
        # Migrate legacy checkpoints before live events can advance the old cursor.
        for src in self._sources().values():
            if self.get_recovery(src.chat_id) is None:
                previous = self.get_progress(src.chat_id)
                if previous is not None:
                    self.set_recovery(src.chat_id, previous)
        self.client.add_event_handler(self._on_new_message, events.NewMessage())
        self.state, self.error, self._was_ok = "online", "", True
        await self.catch_up()
        await self._watchdog()

    async def _drop_client(self) -> None:
        c, self.client = self.client, None
        if c:
            try:
                await c.disconnect()
            except Exception:
                pass

    def _set_offline(self) -> None:
        if self.state not in ("need_login", "qr_wait", "need_password", "no_api"):
            self.state = "offline"
        self._notify_problem()

    def _notify_problem(self) -> None:
        if self._was_ok and self.on_problem:
            self._was_ok = False
            self._spawn(self.on_problem("Нет связи с Telegram. Продолжу автоматически, заявки не потеряются."))

    # ------------------------------------------------------------------ login
    async def _login_flow(self) -> None:
        from telethon import errors

        self.state = "need_login"
        while True:
            await self._login_wanted.wait()
            self._login_wanted.clear()
            self.state = "qr_wait"
            qr = await self.client.qr_login()
            deadline = time.time() + 300
            try:
                while time.time() < deadline:
                    self.qr_url, self.qr_rev = qr.url, self.qr_rev + 1
                    try:
                        await qr.wait(timeout=25)
                        self.qr_url = ""
                        return
                    except asyncio.TimeoutError:
                        await qr.recreate()
            except errors.SessionPasswordNeededError:
                self.qr_url = ""
                await self._ask_password()
                return
            self.qr_url, self.state = "", "need_login"
            self.error = "QR-код устарел. Нажмите «Войти в Telegram» ещё раз."

    async def _ask_password(self) -> None:
        from telethon import errors

        for _ in range(5):
            self.state = "need_password"
            self._pw_future = asyncio.get_running_loop().create_future()
            pw = await asyncio.wait_for(self._pw_future, 300)
            try:
                await self.client.sign_in(password=pw)
                self.error = ""
                return
            except errors.PasswordHashInvalidError:
                self.error = "Неверный пароль. Попробуйте ещё раз."
        raise RuntimeError("too many wrong passwords")

    # ------------------------------------------------------------------ updates
    def _sources(self) -> dict:
        return {s.chat_id: s for s in self.get_sources() if s.enabled and s.chat_id}

    def _spawn(self, coro) -> None:
        t = asyncio.create_task(coro)
        self._tasks.add(t)
        t.add_done_callback(self._tasks.discard)

    async def cancel_tasks(self) -> None:
        tasks = list(self._tasks | self._live_tasks)
        for t in tasks:
            t.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    async def _on_new_message(self, event) -> None:
        if not self.is_running() or self.state != "online":
            return
        received = time.time()
        m = event.message
        if (getattr(m, "out", False) and not m.post) or not (m.message or "").strip():
            return  # own messages in groups are ignored; own channel posts are allowed (E2E test)
        src = self._sources().get(event.chat_id)
        if not src:
            return
        if len(self._live_tasks) >= MAX_LIVE_TASKS:
            # Leave the durable recovery checkpoint untouched.
            self._catchup_pending = True
            return
        task = asyncio.create_task(self._safe_handle(m, src, received))
        self._live_tasks.add(task)
        task.add_done_callback(self._live_tasks.discard)

    async def _safe_handle(self, m, src, received: float) -> None:
        try:
            await self.on_message(await self._to_incoming(m, src, received))
        except Exception:
            self._catchup_pending = True
            log.exception("handling message failed")

    async def _to_incoming(self, m, src, received: float) -> Incoming:
        from telethon import types

        sender = m.sender or await m.get_sender()
        chat = m.chat or await m.get_chat()
        is_user = isinstance(sender, types.User) and not sender.bot
        uname = getattr(chat, "username", "") or ""
        links = [e.url for e in (m.entities or []) if isinstance(e, types.MessageEntityTextUrl) and e.url]
        return Incoming(
            source_id=src.id, source_title=src.title, chat_id=src.chat_id, msg_id=m.id, text=m.message or "",
            posted_at=m.date.timestamp(), received_at=received, links=links,
            author_user_id=sender.id if is_user else 0,
            author_access_hash=(sender.access_hash or 0) if is_user else 0,
            author_username=(sender.username or "") if is_user else "",
            channel_username=uname, link=f"https://t.me/{uname}/{m.id}" if uname else "")

    async def catch_up(self) -> None:
        """Recover in ascending order, independently of live-message high water marks.
        A bounded pass resumes on the next health check if more work remains.
        No history polling when no recovery is pending.
        """
        from telethon import errors
        async with self._catchup_lock:
            if time.monotonic() < getattr(self, "_catchup_after", 0):
                self._catchup_pending = True
                return
            self._catchup_pending = False
            if self.state != "online" or self.client is None or not self.is_running():
                return
            client = self.client
            for src in list(self._sources().values()):
                def active():
                    current = self._sources().get(src.chat_id)
                    return (self.client is client and self.state == "online"
                            and self.is_running() and current is not None and current.id == src.id)
                try:
                    if not active():
                        continue
                    last = self.get_recovery(src.chat_id)
                    if last is None:
                        # Initial enrollment starts from now; normal new sources
                        # have a checkpoint initialized by the source-add handler.
                        msgs = await client.get_messages(src.chat_id, limit=1)
                        if active():
                            self.set_recovery(src.chat_id, msgs[0].id if msgs else 0)
                        continue
                    for _ in range(CATCHUP_BATCHES):
                        count = 0
                        async for m in client.iter_messages(src.chat_id, min_id=last,
                                                            reverse=True, limit=CATCHUP_LIMIT):
                            if not active():
                                break
                            if m.id <= last:
                                raise RuntimeError("non-increasing recovery cursor")
                            if (m.message or "").strip() and (m.post or not m.out):
                                result = await self.on_message(await self._to_incoming(m, src, time.time()))
                                if result == "not_running":
                                    break
                            # Advance only after successful ingestion or intentional ignore.
                            # Replays after a crash are deduplicated by the engine.
                            if not active():
                                break
                            self.set_recovery(src.chat_id, m.id)
                            last = m.id
                            count += 1
                        if not active() or count < CATCHUP_LIMIT:
                            break
                    else:
                        self._catchup_pending = True
                except errors.FloodWaitError as e:
                    # Do not retry until Telegram's requested pause has elapsed.
                    self._catchup_pending = True
                    self._catchup_after = max(getattr(self,"_catchup_after",0), time.monotonic() + e.seconds)
                    log.warning("catch-up paused by Telegram")
                    return
                except Exception as e:
                    self._catchup_pending = True
                    log.warning("catch-up failed for %s: %s", src.title, type(e).__name__)

    async def _watchdog(self) -> None:
        from telethon import functions

        fails = 0
        while True:
            await asyncio.sleep(WATCHDOG_S)
            try:
                await asyncio.wait_for(self.client(functions.updates.GetStateRequest()), 20)
            except asyncio.CancelledError:
                raise
            except Exception:
                fails += 1
                if self.state == "online":
                    self.state = "offline"
                    self._notify_problem()
                if fails >= WATCHDOG_FAILS_TO_RESET:
                    raise ConnectionError("watchdog: connection stuck, restarting session")
                continue
            if fails or self.state != "online":
                fails, self.state, self._was_ok = 0, "online", True
                await self.catch_up()
            elif self._catchup_pending:
                await self.catch_up()

    # ------------------------------------------------------------------ sources
    @staticmethod
    def _eligible_source(entity) -> bool:
        from telethon import types
        return (isinstance(entity, (types.Chat, types.Channel))
                and not any(getattr(entity, k, False) for k in
                            ("left", "deactivated", "migrated_to", "noforwards")))

    async def _member_dialogs(self):
        """Explicit local source picker, bounded to 500 dialogs; no message history read."""
        from telethon import errors, utils
        if self.state != "online" or self.client is None:
            raise NotSent("Telegram не подключён")
        client = self.client
        try:
            async for dialog in client.iter_dialogs(limit=500):
                if client is not self.client or self.state != "online":
                    raise NotSent("Соединение с Telegram изменилось. Повторите выбор.")
                if self._eligible_source(dialog.entity):
                    yield utils.get_peer_id(dialog.entity), dialog.entity
        except errors.FloodWaitError as e:
            raise NotSent(f"Telegram просит подождать {e.seconds} с и повторить")

    async def list_member_sources(self) -> list:
        added = {s.chat_id for s in self.get_sources()}
        return [{"chat_id": str(cid), "title": entity.title}
                async for cid, entity in self._member_dialogs() if cid not in added]

    async def _source_info(self, entity, link="") -> dict:
        from telethon import utils
        if not self._eligible_source(entity):
            raise NotSent("Источник недоступен, покинут или защищён от копирования")
        chat_id = utils.get_peer_id(entity)
        if any(s.chat_id == chat_id for s in self.get_sources()):
            raise NotSent("Этот канал уже добавлен")
        client = self.client
        if self.state != "online" or client is None:
            raise NotSent("Telegram не подключён")
        msgs = await client.get_messages(entity, limit=1)
        if client is not self.client or self.state != "online":
            raise NotSent("Соединение с Telegram изменилось. Повторите выбор.")
        # Baseline is committed by the HTTP handler only after the duplicate check.
        return {"chat_id": chat_id, "title": getattr(entity, "title", "") or link,
                "username": getattr(entity, "username", "") or "",
                "last_msg_id": msgs[0].id if msgs else 0}

    async def add_member_source(self, chat_id: int) -> dict:
        from telethon import errors
        async for cid, entity in self._member_dialogs():
            if cid == chat_id:
                try:
                    return await self._source_info(entity)
                except errors.FloodWaitError as e:
                    raise NotSent(f"Telegram просит подождать {e.seconds} с и повторить")
        raise NotSent("Канал не найден в ваших доступных диалогах")

    async def add_source(self, link: str) -> dict:
        """Resolve a channel/group link, join only when needed."""
        from telethon import errors, functions, types
        if self.state != "online" or self.client is None:
            raise NotSent("Telegram не подключён")
        client = self.client
        link = link.strip()
        inv = re.fullmatch(r"(?:https?://)?(?:t|telegram)\.me/(?:\+|joinchat/)([\w-]+)/?", link)
        try:
            if inv:
                checked = await client(functions.messages.CheckChatInviteRequest(inv.group(1)))
                if isinstance(checked, types.ChatInviteAlready):
                    entity = checked.chat
                else:
                    if getattr(checked, "noforwards", False):
                        raise NotSent("Источник защищён от копирования")
                    try:
                        upd = await client(functions.messages.ImportChatInviteRequest(inv.group(1)))
                        entity = upd.chats[0]
                    except errors.UserAlreadyParticipantError:
                        checked = await client(functions.messages.CheckChatInviteRequest(inv.group(1)))
                        if not isinstance(checked, types.ChatInviteAlready):
                            raise NotSent("Выберите канал из списка ваших диалогов")
                        entity = checked.chat
            else:
                m = re.fullmatch(r"(?:https?://)?(?:(?:t|telegram)\.me/)?@?([A-Za-z][A-Za-z0-9_]{4,31})(?:/\d+)?/?", link)
                if not m:
                    raise ValueError("Не похоже на ссылку на канал. Пример: https://t.me/название")
                entity = await client.get_entity(m.group(1))
                if not isinstance(entity, (types.Chat, types.Channel)):
                    raise NotSent("Нужен канал или группа, а не личный профиль")
                if isinstance(entity, types.Channel) and getattr(entity, "left", False):
                    if getattr(entity, "noforwards", False):
                        raise NotSent("Источник защищён от копирования")
                    try:
                        upd = await client(functions.channels.JoinChannelRequest(entity))
                        entity = next((e for e in upd.chats if e.id == entity.id), entity)
                    except errors.UserAlreadyParticipantError:
                        entity = await client.get_entity(m.group(1))
            if client is not self.client or self.state != "online":
                raise NotSent("Соединение с Telegram изменилось. Повторите выбор.")
            return await self._source_info(entity, link)
        except errors.InviteRequestSentError:
            raise NotSent("Запрос на вступление отправлен. После одобрения выберите канал из диалогов")
        except (errors.UsernameNotOccupiedError, errors.InviteHashInvalidError, errors.InviteHashExpiredError):
            raise ValueError("Канал не найден или ссылка недействительна")
        except errors.FloodWaitError as e:
            raise NotSent(f"Telegram просит подождать {e.seconds} с и повторить")

    # ------------------------------------------------------------------ sending
    async def send(self, contact: Contact, text: str) -> int:
        """Returns Telegram's message id (server-side confirmation).
        NotSent = certainly not delivered; UnknownOutcome = may have been delivered."""
        from telethon import errors, types

        if self.state != "online" or not self.client:
            raise NotSent("нет связи с Telegram", retryable=True)
        try:
            if contact.user_id and contact.access_hash:
                peer = types.InputPeerUser(contact.user_id, contact.access_hash)
            else:
                peer = await self.client.get_input_entity(contact.username)
        except (errors.UsernameNotOccupiedError, errors.UsernameInvalidError, ValueError):
            raise NotSent("получатель не найден в Telegram")
        except errors.FloodWaitError as e:
            raise FloodWait(e.seconds)
        except (ConnectionError, OSError, asyncio.TimeoutError):
            raise NotSent("нет связи с Telegram", retryable=True)
        try:
            msg = await self.client.send_message(peer, text, link_preview=False)
            return msg.id
        except errors.FloodWaitError as e:
            raise FloodWait(e.seconds)
        except errors.PeerFloodError:
            raise FloodWait(24 * 3600)
        except (errors.UserPrivacyRestrictedError, errors.UserIsBlockedError,
                errors.InputUserDeactivatedError, errors.UserDeactivatedError):
            raise NotSent("получатель не принимает сообщения от незнакомых")
        except (errors.RPCError,) as e:
            raise NotSent(f"Telegram отклонил сообщение ({type(e).__name__})")
        except Exception as e:  # network error after the request was possibly sent
            raise UnknownOutcome(type(e).__name__)
