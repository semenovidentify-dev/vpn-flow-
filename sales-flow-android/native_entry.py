import os
import asyncio
import re
import hmac
import hashlib
import time
from aiohttp import web
from sf import tgclient, service, web as panel

TG = tgclient.TelegramService
def start_phone(self, phone):
    if self.state != "need_login" or self._login_wanted.is_set():
        raise ValueError("Вход уже выполняется")
    phone = re.sub(r"[\s()-]", "", phone)
    if not re.fullmatch(r"\+[1-9][0-9]{6,14}", phone):
        raise ValueError("Номер в международном формате")
    self._native_phone = phone
    self.state = "phone_request"
    self.error = ""
    self._login_wanted.set()

def submit_code(self, code):
    future = getattr(self, "_native_code", None)
    if self.state != "phone_wait" or future is None or future.done():
        raise ValueError("Код сейчас не ожидается")
    code = re.sub(r"\s", "", code)
    if not re.fullmatch(r"[0-9]{4,8}", code):
        raise ValueError("Введите код из Telegram")
    self.state = "phone_check"
    future.set_result(code)

async def phone_flow(self, phone):
    from telethon import errors
    try:
        sent = await asyncio.wait_for(self.client.send_code_request(phone), 45)
        for _ in range(3):
            self._native_code = asyncio.get_running_loop().create_future()
            self.state = "phone_wait"
            code = await asyncio.wait_for(self._native_code, 300)
            try:
                await asyncio.wait_for(self.client.sign_in(phone=phone, code=code, phone_code_hash=sent.phone_code_hash), 45)
                return True
            except errors.PhoneCodeInvalidError:
                self.error = "Неверный код"
            except errors.SessionPasswordNeededError:
                await self._ask_password()
                return True
        self.error = "Начните вход заново"
    except errors.ApiIdInvalidError:
        self.error = "Telegram не принял API ID или API Hash. Проверьте ключи."
    except errors.PhoneNumberInvalidError:
        self.error = "Telegram не принял номер. Проверьте международный формат."
    except errors.PhoneCodeExpiredError:
        self.error = "Код истёк. Запросите новый."
    except errors.FloodWaitError as e:
        self.error = f"Telegram просит подождать {e.seconds} с. Не запрашивайте код повторно."
    except asyncio.TimeoutError:
        self.error = "Время ожидания истекло. Начните вход заново."
    except errors.RPCError:
        self.error = "Telegram отклонил вход. Проверьте данные и повторите позже."
    finally:
        self._native_code = None
    return False

async def login_flow(self):
    from telethon import errors
    while True:
        self.state = "need_login"
        await self._login_wanted.wait()
        self._login_wanted.clear()
        phone = getattr(self, "_native_phone", None)
        self._native_phone = None
        if phone:
            if await phone_flow(self, phone): return
            continue
        self.state = "qr_wait"
        try:
            qr = await asyncio.wait_for(self.client.qr_login(), 45)
            deadline = time.monotonic() + 300
            while time.monotonic() < deadline:
                self.qr_url, self.qr_rev = qr.url, self.qr_rev + 1
                try:
                    await qr.wait(timeout=25)
                    return
                except asyncio.TimeoutError:
                    await asyncio.wait_for(qr.recreate(), 45)
        except errors.SessionPasswordNeededError:
            self.qr_url = ""
            await self._ask_password()
            return
        except (errors.RPCError, asyncio.TimeoutError):
            self.error = "Не удалось получить QR"
        finally:
            self.qr_url = ""

original_start = TG.start_login
def guarded_start(self):
    if self.state != "need_login" or self._login_wanted.is_set():
        raise ValueError("Вход уже выполняется")
    self.state = "qr_request"
    original_start(self)

TG.start_login = guarded_start
TG._login_flow = login_flow
TG.start_phone = start_phone
TG.submit_code = submit_code
def reset_api_keys(ctx):
    """Only before the first successful login and while no login is active."""
    if (ctx.settings.settings.owner_user_id or ctx.tg.me is not None
            or ctx.engine.running or ctx.settings.settings.running
            or ctx.tg.state != "need_login" or ctx.tg.api is None
            or ctx.tg._login_wanted.is_set()):
        raise ValueError("Сброс доступен только до первого успешного входа и вне активной авторизации")
    ctx.secrets.clear_tg_api()
    ctx.tg.state = "resetting_api"
    asyncio.get_running_loop().call_later(.75, ctx.request_quit)

original_make = panel.make_app
def make_app(ctx):
    app = original_make(ctx)
    app._client_max_size = 64 * 1024
    @web.middleware
    async def proof(request, handler):
        if request.host != f"127.0.0.1:{ctx.port}" or "t" in request.query:
            raise web.HTTPForbidden()
        if request.path == "/api/android/proof":
            nonce = request.query.get("nonce", "")
            if request.method != "GET" or request.host != f"127.0.0.1:{ctx.port}" or not re.fullmatch(r"[A-Za-z0-9_-]{32}", nonce):
                raise web.HTTPForbidden()
            digest = hmac.new(ctx.secrets.web_token().encode(), nonce.encode("ascii"), hashlib.sha256).hexdigest()
            return web.Response(text=digest, headers={"Cache-Control": "no-store"})
        if request.path.startswith("/api/") and request.method not in ("GET", "HEAD"):
            if request.headers.get("Origin") != f"http://127.0.0.1:{ctx.port}" or request.content_type != "application/json":
                raise web.HTTPForbidden()
        return await handler(request)
    app.middlewares.insert(0, proof)
    async def secure_headers(request, response):
        response.headers["Cache-Control"] = "no-store"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Content-Security-Policy"] = "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"
    app.on_response_prepare.append(secure_headers)
    async def read(request, key):
        if request.content_type != "application/json" or request.headers.get("Origin") != f"http://127.0.0.1:{ctx.port}":
            raise web.HTTPForbidden()
        d = await request.json()
        if not isinstance(d, dict): raise ValueError("Ожидается JSON")
        return str(d.get(key, "")).strip()
    async def phone(request):
        ctx.tg.start_phone(await read(request,"phone"))
        return web.json_response({"ok":True})
    async def code(request):
        ctx.tg.submit_code(await read(request,"code"))
        return web.json_response({"ok":True})
    async def reset_api(request):
        if await read(request, "confirm") != "True":
            raise ValueError("Подтвердите сброс")
        reset_api_keys(ctx)
        return web.json_response({"ok": True})
    app.router.add_post("/api/android/reset-api", reset_api)
    app.router.add_post("/api/android/phone", phone)
    app.router.add_post("/api/android/code", code)
    return app
panel.make_app = make_app
service.set_autostart = lambda on: None

def run(path):
    os.environ["SALESFLOW_HOME"] = path
    os.environ["SALESFLOW_PORT"] = "47822"
    from sf import app
    # WEB_PORT was imported before run; override the dataclass default via constructor.
    from sf import config
    config.WEB_PORT = 47822
    return app.main()
