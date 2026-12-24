"""Notification bot (Telegram Bot API over HTTPS long polling).
Webhooks are intentionally not used: they need a public server; long polling is
push-like (the server holds the request until an update exists) and works behind NAT.

NOT exercised by automated tests (needs a real bot token) — see docs/E2E_TEST.md.
"""
from __future__ import annotations

import asyncio
import html
import logging
import re

log = logging.getLogger("sf.bot")

_TOKEN_RX = re.compile(r"\d{6,12}:[A-Za-z0-9_-]{30,}")


class BotApiError(Exception):
    pass


class BotApiRejected(BotApiError):
    """The request was not delivered (API rejection or failure before connection)."""
    def __init__(self, message, retry_after=0):
        super().__init__(message)
        self.retry_after = retry_after


class BotApiUncertain(BotApiError):
    """A response was lost; sendMessage may have reached Telegram."""


def redact(s: str) -> str:
    return _TOKEN_RX.sub("***", s)


class BotService:
    def __init__(self, get_token, get_settings, get_owner_id, on_action):
        self.get_token, self.get_settings, self.get_owner_id = get_token, get_settings, get_owner_id
        self.on_action = on_action  # async (action: 'ok'|'no', lead_id) -> toast text
        self.online = False
        self.username = ""
        self.chats: dict[int, dict] = {}  # chats seen in recent updates (for the group picker)
        self._wake = asyncio.Event()
        self._session = None

    def wake(self) -> None:
        self._wake.set()

    async def _http(self):
        import aiohttp

        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session

    async def call(self, method: str, params: dict | None = None, timeout: float = 15, token: str | None = None):
        import aiohttp

        token = token or self.get_token()
        if not token:
            raise BotApiError("Токен бота не задан")
        try:
            s = await self._http()
            async with s.post(f"https://api.telegram.org/bot{token}/{method}", json=params or {}, allow_redirects=False,
                              timeout=aiohttp.ClientTimeout(total=timeout)) as r:
                data = await r.json(content_type=None)
        except asyncio.CancelledError:
            raise
        except aiohttp.ClientConnectorError as e:
            # DNS/refused connection: no request could reach the endpoint.
            raise BotApiRejected(f"сеть: {type(e).__name__}") from None
        except Exception as e:  # never include the URL (it contains the token)
            raise BotApiUncertain(f"сеть: {type(e).__name__}") from None
        if not isinstance(data, dict) or type(data.get("ok")) is not bool:
            raise BotApiUncertain("Неизвестный ответ Telegram Bot API")
        if not data["ok"]:
            value=(data.get("parameters") or {}).get("retry_after",0)
            retry_after=value if type(value) is int and value>0 else 0
            raise BotApiRejected(redact(str(data.get("description", "ошибка Telegram Bot API"))),retry_after)
        return data["result"]

    async def validate(self, token: str) -> str:
        me = await self.call("getMe", token=token)
        return me.get("username", "")

    # ------------------------------------------------------------------ notifier interface
    async def send_card(self, lead_id: int, text: str, buttons: bool) -> int:
        chat = self.get_settings().bot_chat_id
        if not chat:
            raise BotApiError("Группа для уведомлений не выбрана")
        params = {"chat_id": chat, "text": html.escape(text)[:4000], "parse_mode": "HTML",
                  "disable_web_page_preview": True}
        if buttons:
            params["reply_markup"] = {"inline_keyboard": [[
                {"text": "Отправить отклик", "callback_data": f"ok:{lead_id}"},
                {"text": "Пропустить", "callback_data": f"no:{lead_id}"}]]}
        return (await self.call("sendMessage", params))["message_id"]

    async def report(self, text: str, kind: str = "sent") -> None:
        n = self.get_settings().notify
        if (kind == "sent" and not n.sent) or (kind == "problems" and not n.problems):
            return
        chat = self.get_settings().bot_chat_id
        if chat:
            await self.call("sendMessage", {"chat_id": chat, "text": html.escape(text)[:4000],
                                            "parse_mode": "HTML", "disable_web_page_preview": True})

    async def problem(self, text: str) -> None:
        await self.report(text, "problems")

    # ------------------------------------------------------------------ polling loop
    async def run(self) -> None:
        offset, delay = 0, 2
        while True:
            token = self.get_token()
            if not token:
                self.online = False
                self._wake.clear()
                await self._wake.wait()
                continue
            try:
                if not self.username:
                    self.username = await self.validate(token)
                    await self.call("deleteWebhook")  # getUpdates fails while a webhook is set
                updates = await self.call(
                    "getUpdates", {"offset": offset, "timeout": 50,
                                   "allowed_updates": ["message", "callback_query", "my_chat_member"]}, timeout=65)
                self.online, delay = True, 2
                for u in updates:
                    offset = u["update_id"] + 1
                    try:
                        await self._handle(u)
                    except BotApiError as e:
                        log.warning("bot update failed: %s", e)
            except asyncio.CancelledError:
                if self._session:
                    await self._session.close()
                raise
            except BotApiError as e:
                self.online = False
                log.warning("bot polling: %s", e)
                await asyncio.sleep(delay)
                delay = min(delay * 2, 30)

    async def _handle(self, u: dict) -> None:
        for key in ("message", "my_chat_member"):
            chat = (u.get(key) or {}).get("chat")
            if chat and chat.get("type") in ("group", "supergroup", "channel"):
                self.chats[chat["id"]] = {"id": chat["id"], "title": chat.get("title", ""), "type": chat["type"]}
        msg = u.get("message")
        if msg and (msg.get("text") or "").startswith("/start") and msg["chat"]["type"] != "private":
            await self.call("sendMessage", {"chat_id": msg["chat"]["id"],
                                            "text": "Группа найдена. Выберите её в приложении Sales Flow."})
        cb = u.get("callback_query")
        if cb:
            await self._callback(cb)

    async def _callback(self, cb: dict) -> None:
        s = self.get_settings()
        m = cb.get("message") or {}
        chat_id = (m.get("chat") or {}).get("id")
        owner = self.get_owner_id()
        if chat_id != s.bot_chat_id or not owner or cb["from"]["id"] != owner:  # fail closed
            await self.call("answerCallbackQuery", {"callback_query_id": cb["id"],
                                                    "text": "Эти кнопки доступны только владельцу."})
            return
        match = re.fullmatch(r"(ok|no):(\d+)", cb.get("data", ""))
        if not match:
            await self.call("answerCallbackQuery", {"callback_query_id": cb["id"]})
            return
        toast = await self.on_action(match.group(1), int(match.group(2)))
        await self.call("answerCallbackQuery", {"callback_query_id": cb["id"], "text": toast[:190]})
        if toast != "Пауза":
            try:
                await self.call("editMessageReplyMarkup", {"chat_id": chat_id, "message_id": m["message_id"],
                                                           "reply_markup": {"inline_keyboard": []}})
            except BotApiError:
                pass
