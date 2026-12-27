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
WATCHDOG_S = 45          # keep-alive/health check, NOT a content poll
WATCHDOG_FAILS_TO_RESET = 3


class TelegramService:
    def __init__(self, home: Path, api, on_message, get_sources, get_progress, set_progress,
                 on_login=None, on_problem=None):
        self.home, self.api = home, api
        self.on_message, self.get_sources = on_message, get_sources
        self.get_progress, self.set_progress = get_progress, set_progress
        self.on_login, self.on_problem = on_login, on_problem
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
        segno.make(self.qr_url, error="m").save(buf, kind="svg", scale=6, border=4,
                                                 dark="#1d1d1f", light="#ffffff")
        return buf.getvalue()

    async def run(self) -> None:
        """Supervisor: reconnect forever with backoff. Cancel to stop."""
        delay = 3
        while True:
            if self.api is None:
                self.state = "no_api"
                await self._api_set.wait()
            started = time.monotonic()
            try:
                await self._session()
                delay = 3
            except asyncio.CancelledError:
                await self._drop_client()
                raise
            except Exception as e:
                self.qr_url = ""
                self._pw_future = None
                self.state = "offline"
                self.error = type(e).__name__
                log.warning("telegram session ended: %s", self.error)
            stable_reset = getattr(self,'stable_reset_s',None)
            if stable_reset and time.monotonic()-started >= stable_reset:
                delay = 3
            self._set_offline()
            await self._drop_client()
            if self.error in getattr(self,'terminal_api_errors',()):
                self.state = 'api_error'
                self._api_set.clear()
                await self._api_set.wait()
                delay = 3
                continue
            await asyncio.sleep(delay)
            delay = min(delay * 2, 60)

    # ------------------------------------------------------------------ session
    async def _session(self) -> None:
        from telethon import TelegramClient, events

        api_id, api_hash = self.api
        session = str(self.home / "telegram")
        self.client = TelegramClient(
            session, api_id, api_hash, device_model=getattr(self, "device_name", "Mac mini"), system_version=getattr(self, "platform", "macOS"),
            app_version="Sales Flow", lang_code="ru", system_lang_code="ru",
            request_retries=getattr(self,'request_retries',5),
            flood_sleep_threshold=getattr(self,'flood_sleep_threshold',60),
            raise_last_call_error=getattr(self,'raise_last_call_error',False),
            connection_retries=getattr(self,'connection_retries',-1), retry_delay=3, auto_reconnect=True)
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
            self._spawn(self.on_problem("Нет связи с Telegram. После восстановления связи проверю пропущенные сообщения."))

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

    async def _on_new_message(self, event) -> None:
        received = time.time()
        m = event.message
        if (getattr(m, "out", False) and not m.post) or not (m.message or "").strip():
            return  # own messages in groups are ignored; own channel posts are allowed (E2E test)
        src = self._sources().get(event.chat_id)
        if not src:
            return
        self._spawn(self._safe_handle(m, src, received))

    async def _safe_handle(self, m, src, received: float) -> None:
        try:
            incoming = await self._to_incoming(m, src, received)
            if incoming is not None:
                await self.on_message(incoming)
        except Exception:
            log.exception("handling message failed")

    async def _to_incoming(self, m, src, received: float) -> Incoming | None:
        from telethon import types

        chat = m.chat or await m.get_chat()
        # Never reproduce messages whose forwarding/copying is restricted.
        if chat is None or getattr(chat, "noforwards", False) or getattr(m, "noforwards", False):
            return None
        sender = m.sender or await m.get_sender()
        is_user = isinstance(sender, types.User) and not sender.bot
        uname = getattr(chat, "username", "") or ""
        link = f"https://t.me/{uname}/{m.id}" if uname else ""
        if not link and isinstance(chat, types.Channel):
            link = f"https://t.me/c/{chat.id}/{m.id}"  # accessible to members only
        links = [e.url for e in (m.entities or []) if isinstance(e, types.MessageEntityTextUrl) and e.url]
        return Incoming(
            source_id=src.id, source_title=src.title, chat_id=src.chat_id, msg_id=m.id, text=m.message or "",
            posted_at=m.date.timestamp(), received_at=received, links=links,
            author_user_id=sender.id if is_user else 0,
            author_access_hash=(sender.access_hash or 0) if is_user else 0,
            author_username=(sender.username or "") if is_user else "",
            channel_username=uname, link=link)

    async def catch_up(self) -> None:
        """Fetch what arrived while we were offline/stopped (no content polling:
        runs at start and after reconnect only). Engine deduplicates and applies freshness."""
        for src in list(self._sources().values()):
            try:
                last = self.get_progress(src.chat_id)
                if last is None:  # first time: only messages from now on
                    msgs = await self.client.get_messages(src.chat_id, limit=1)
                    self.set_progress(src.chat_id, msgs[0].id if msgs else 0)
                    continue
                async for m in self.client.iter_messages(src.chat_id, min_id=last, reverse=True,
                                                         limit=CATCHUP_LIMIT):
                    if (m.message or "").strip() and (m.post or not m.out):
                        incoming = await self._to_incoming(m, src, time.time())
                        if incoming is not None:
                            await self.on_message(incoming)
            except Exception as e:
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

    # ------------------------------------------------------------------ sources
    @staticmethod
    def _eligible_chat(entity) -> bool:
        from telethon import types
        return (isinstance(entity, (types.Chat, types.Channel))
                and not any(getattr(entity, flag, False) for flag in
                            ("left", "kicked", "deactivated", "migrated_to", "noforwards")))

    def _require_online(self) -> None:
        if self.state != "online" or self.client is None:
            raise NotSent("Telegram не подключён")

    async def list_source_dialogs(self) -> list[dict]:
        """Only groups/channels this account has joined. No private DMs or access hashes."""
        from telethon import errors, types, utils

        self._require_online()
        added = {s.chat_id for s in self.get_sources()}
        chats = []
        try:
            async for dialog in self.client.iter_dialogs(ignore_migrated=True):
                entity = dialog.entity
                if not self._eligible_chat(entity):
                    continue
                chat_id = utils.get_peer_id(entity)
                if chat_id in added:
                    continue
                chats.append({"chat_id": chat_id, "title": entity.title,
                              "kind": "channel" if isinstance(entity, types.Channel)
                              and entity.broadcast else "group"})
        except errors.FloodWaitError as e:
            raise ValueError(f"Telegram просит подождать {e.seconds} с и повторить")
        return chats

    async def _register_entity(self, entity) -> dict:
        from telethon import utils

        if not self._eligible_chat(entity):
            raise ValueError("Группа недоступна или ограничивает копирование сообщений")
        chat_id = utils.get_peer_id(entity)
        if any(s.chat_id == chat_id for s in self.get_sources()):
            raise ValueError("Этот источник уже добавлен")
        msgs = await self.client.get_messages(entity, limit=1)
        self.set_progress(chat_id, msgs[0].id if msgs else 0)
        return {"chat_id": chat_id, "title": entity.title,
                "username": getattr(entity, "username", "") or ""}

    async def add_dialog_source(self, chat_id: int) -> dict:
        """Revalidate membership at selection time; never join another chat by ID."""
        from telethon import errors, utils

        self._require_online()
        try:
            async for dialog in self.client.iter_dialogs(ignore_migrated=True):
                if utils.get_peer_id(dialog.entity) == chat_id:
                    return await self._register_entity(dialog.entity)
        except errors.FloodWaitError as e:
            raise ValueError(f"Telegram просит подождать {e.seconds} с и повторить")
        raise ValueError("Группа отсутствует в ваших чатах. Вступите в неё в Telegram.")

    async def add_source(self, link: str) -> dict:
        """Resolve a channel/group link, join if needed, return source fields."""
        from telethon import errors, functions, types

        self._require_online()
        link = link.strip()
        inv = re.fullmatch(r"(?:https?://)?(?:t|telegram)\.me/(?:\+|joinchat/)([\w-]+)/?", link)
        try:
            if inv:
                invite_hash = inv.group(1)
                invite = await self.client(functions.messages.CheckChatInviteRequest(invite_hash))
                if isinstance(invite, types.ChatInviteAlready):
                    entity = invite.chat
                else:
                    try:
                        upd = await self.client(functions.messages.ImportChatInviteRequest(invite_hash))
                        entity = upd.chats[0]
                    except errors.UserAlreadyParticipantError:
                        invite = await self.client(functions.messages.CheckChatInviteRequest(invite_hash))
                        if not isinstance(invite, types.ChatInviteAlready):
                            raise ValueError("Выберите группу из списка своих чатов")
                        entity = invite.chat
            else:
                m = re.fullmatch(r"(?:https?://)?(?:(?:t|telegram)\.me/)?@?([A-Za-z][A-Za-z0-9_]{4,31})(?:/\d+)?/?", link)
                if not m:
                    raise ValueError("Вставьте ссылку на группу или выберите её из своих чатов")
                entity = await self.client.get_entity(m.group(1))
                if isinstance(entity, types.User):
                    raise ValueError("Это личный профиль. Нужен канал или группа.")
                if getattr(entity, "noforwards", False):
                    raise ValueError("Группа ограничивает копирование сообщений")
                if isinstance(entity, types.Channel) and getattr(entity, "left", True):
                    try:
                        await self.client(functions.channels.JoinChannelRequest(entity))
                    except errors.UserAlreadyParticipantError:
                        pass
                    entity = await self.client.get_entity(entity)
            return await self._register_entity(entity)
        except errors.InviteRequestSentError:
            raise ValueError("Запрос на вступление отправлен. После одобрения выберите группу из своих чатов.")
        except (errors.UsernameNotOccupiedError, errors.InviteHashInvalidError, errors.InviteHashExpiredError):
            raise ValueError("Группа не найдена или ссылка недействительна")
        except errors.ChannelPrivateError:
            raise ValueError("Нет доступа к группе. Вступите в неё по приглашению.")
        except errors.FloodWaitError as e:
            raise ValueError(f"Telegram просит подождать {e.seconds} с и повторить")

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
