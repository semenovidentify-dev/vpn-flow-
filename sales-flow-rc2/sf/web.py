"""Local web UI + JSON API. Bound to 127.0.0.1 only. Protection against other local
processes and web pages: random token in an HttpOnly SameSite=Strict cookie, Host and
Origin checks, JSON-only mutations."""
from __future__ import annotations

import hmac
import os
import re
import resource
import subprocess
import time
import uuid
from pathlib import Path

from aiohttp import web

from . import __version__
from .catalog import CATALOG
from .models import ALL_SERVICE_KEYS, SERVICE_LABELS

STATIC = Path(__file__).parent / "static"


def _percentile(xs: list[float], p: float) -> float | None:
    if not xs:
        return None
    xs = sorted(xs)
    return round(xs[min(len(xs) - 1, int(len(xs) * p))], 2)


def _lat(rows, a, b):
    xs = [r[b] - r[a] for r in rows if r.get(a) and r.get(b) and r[b] >= r[a]]
    return {"n": len(xs), "p50": _percentile(xs, .5), "p95": _percentile(xs, .95)}


def make_app(ctx) -> web.Application:
    token = ctx.secrets.web_token()
    port = ctx.port

    @web.middleware
    async def guard(request: web.Request, handler):
        if request.host not in (f"127.0.0.1:{port}", f"localhost:{port}"):
            return web.Response(status=403, text="bad host")
        if request.path == "/" and "t" in request.query:
            if hmac.compare_digest(request.query["t"], token):
                resp = web.HTTPFound("/")
                resp.set_cookie("sf_token", token, httponly=True, samesite="Strict", path="/")
                raise resp
            return web.Response(status=403, text="bad token")
        if not hmac.compare_digest(request.cookies.get("sf_token", ""), token):
            return web.Response(status=403, content_type="text/html", charset="utf-8",
                                text="<meta charset=utf-8><body style='font:16px system-ui;padding:2rem'>"
                                     "Откройте Sales Flow из папки «Программы».")
        if request.method != "GET":
            origin = request.headers.get("Origin")
            if origin and origin not in (f"http://127.0.0.1:{port}", f"http://localhost:{port}"):
                return web.Response(status=403, text="bad origin")
        try:
            return await handler(request)
        except web.HTTPException:
            raise
        except ValueError as e:
            return web.json_response({"error": str(e)}, status=400)
        except Exception as e:
            ctx.log.exception("api error")
            return web.json_response({"error": f"Внутренняя ошибка ({type(e).__name__})"}, status=500)

    app = web.Application(middlewares=[guard])
    r = web.RouteTableDef()
    S = lambda: ctx.settings.settings  # noqa: E731

    async def body(request):
        try:
            d = await request.json()
        except Exception:
            raise ValueError("ожидается JSON")
        if not isinstance(d, dict):
            raise ValueError("ожидается объект JSON")
        return d

    def source_status(src):
        if not src.enabled:
            return "off"
        return "ok" if ctx.tg.state == "online" else "wait"

    @r.get("/")
    async def index(_):
        return web.FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-store"})

    @r.get("/api/state")
    async def state(_):
        s = S()
        today = time.mktime(time.localtime()[:3] + (0, 0, 0, 0, 0, -1))
        tg_ok, bot_ok = ctx.tg.state == "online", ctx.bot.online
        return web.json_response({
            "version": __version__, "running": ctx.engine.running, "mode": s.mode,
            "counts": {"today": ctx.store.counts(today), "total": ctx.store.counts()},
            "telegram": {"state": ctx.tg.state, "error": ctx.tg.error, "qr_rev": ctx.tg.qr_rev,
                         "user": ("@" + ctx.tg.me.username) if ctx.tg.me and ctx.tg.me.username else
                                 (ctx.tg.me.first_name if ctx.tg.me else "")},
            "bot": {"has_token": bool(ctx.secrets.get("bot_token")), "online": bot_ok, "username": ctx.bot.username,
                    "chat_title": s.bot_chat_title, "chat_selected": bool(s.bot_chat_id)},
            "sources": [{"id": x.id, "title": x.title, "enabled": x.enabled, "status": source_status(x)}
                        for x in s.sources],
            "setup": {"telegram": tg_ok, "bot": bool(ctx.secrets.get("bot_token")) and bool(ctx.bot.username),
                      "chat": bool(s.bot_chat_id), "sources": any(x.enabled for x in s.sources)},
            "autostart": s.autostart,
        })

    @r.post("/api/engine")
    async def engine(request):
        d = await body(request)
        want = bool(d.get("running"))
        if want:
            st = S()
            if ctx.tg.state != "online":
                raise ValueError("Сначала войдите в Telegram")
            if not st.bot_chat_id:
                raise ValueError("Сначала выберите группу для уведомлений")
            if not any(x.enabled for x in st.sources):
                raise ValueError("Добавьте хотя бы один источник")
        ctx.engine.running = want
        S().running = want
        ctx.settings.save()
        if want:
            ctx.spawn(ctx.tg.catch_up())  # pick up anything published while stopped (freshness rules apply)
        return web.json_response({"running": want})

    @r.post("/api/mode")
    async def mode(request):
        d = await body(request)
        if d.get("mode") not in ("search", "approve", "auto"):
            raise ValueError("неизвестный режим")
        S().mode = d["mode"]
        ctx.settings.save()
        return web.json_response({"mode": S().mode})

    @r.get("/api/settings")
    async def get_settings(_):
        import dataclasses
        s = S()
        d = dataclasses.asdict(s)
        d["service_labels"] = SERVICE_LABELS
        d["has_ai_key"] = bool(ctx.secrets.get("ai_api_key"))
        d.pop("sources", None)
        return web.json_response(d)

    @r.put("/api/settings")
    async def put_settings(request):
        d = await body(request)
        ctx.settings.update_from_ui(d)
        if "ai_api_key" in d and isinstance(d["ai_api_key"], str) and d["ai_api_key"].strip():
            ctx.secrets.set("ai_api_key", d["ai_api_key"].strip())
        if "autostart" in d:
            S().autostart = bool(d["autostart"])
            ctx.settings.save()
            ctx.set_autostart(S().autostart)
        return web.json_response({"ok": True})

    # ---- telegram
    @r.post("/api/telegram/login")
    async def tg_login(_):
        if ctx.tg.state == "no_api":
            raise ValueError("Сначала сохраните ключи Telegram API")
        ctx.tg.start_login()
        return web.json_response({"ok": True})

    @r.post("/api/telegram/api")
    async def tg_api(request):
        if ctx.tg.api is not None:
            raise ValueError("Ключи Telegram API уже заданы")
        d = await body(request)
        try:
            api_id = int(str(d.get("api_id", "")).strip())
        except ValueError:
            raise ValueError("api_id — это число")
        api_hash = str(d.get("api_hash", "")).strip().lower()
        if not re.fullmatch(r"[0-9a-f]{32}", api_hash):
            raise ValueError("api_hash — 32 символа: цифры и буквы a–f")
        ctx.secrets.set("tg_api_id", str(api_id))
        ctx.secrets.set("tg_api_hash", api_hash)
        ctx.tg.set_api((api_id, api_hash))
        return web.json_response({"ok": True})

    @r.get("/api/telegram/qr.svg")
    async def tg_qr(_):
        svg = ctx.tg.qr_svg()
        if not svg:
            return web.Response(status=404)
        return web.Response(body=svg, content_type="image/svg+xml", headers={"Cache-Control": "no-store"})

    @r.post("/api/telegram/password")
    async def tg_pw(request):
        ctx.tg.submit_password(str((await body(request)).get("password", "")))
        return web.json_response({"ok": True})

    @r.post("/api/telegram/logout")
    async def tg_logout(_):
        ctx.engine.running = False
        S().running = False
        ctx.settings.save()
        await ctx.tg.logout()
        return web.json_response({"ok": True})

    # ---- bot
    @r.post("/api/bot/token")
    async def bot_token(request):
        tok = str((await body(request)).get("token", "")).strip()
        if not re.fullmatch(r"\d{6,12}:[A-Za-z0-9_-]{30,}", tok):
            raise ValueError("Это не похоже на токен бота. Он выглядит как 123456789:AA…")
        from .botapi import BotApiError
        try:
            username = await ctx.bot.validate(tok)
        except BotApiError as e:
            raise ValueError(f"Telegram не принял токен: {e}")
        ctx.secrets.set("bot_token", tok)
        ctx.bot.username = username
        ctx.bot.wake()
        return web.json_response({"username": username})

    @r.get("/api/bot/chats")
    async def bot_chats(_):
        return web.json_response({"chats": list(ctx.bot.chats.values())})

    @r.post("/api/bot/chat")
    async def bot_chat(request):
        cid = (await body(request)).get("chat_id")
        chat = ctx.bot.chats.get(cid)
        if not chat:
            raise ValueError("Группа не найдена. Напишите в ней /start.")
        S().bot_chat_id, S().bot_chat_title = chat["id"], chat["title"]
        ctx.settings.save()
        await ctx.bot.report("✅ Sales Flow подключён. Сюда будут приходить заказы и отчёты.", "problems")
        return web.json_response({"title": chat["title"]})

    # ---- sources
    @r.get("/api/catalog")
    async def catalog(_):
        return web.json_response({"providers": CATALOG, "sources": [
            {"id": x.id, "title": x.title, "enabled": x.enabled, "status": source_status(x)} for x in S().sources]})

    @r.get("/api/source-dialogs")
    async def source_dialogs(_):
        from .models import NotSent
        try:
            chats = await ctx.tg.list_source_dialogs()
        except NotSent as e:
            raise ValueError(e.reason)
        return web.json_response({"chats": [
            c for c in chats if c["chat_id"] != S().bot_chat_id]}, headers={"Cache-Control": "no-store"})

    @r.post("/api/sources")
    async def add_source(request):
        d = await body(request)
        link = str(d.get("link", "")).strip()
        chat_id = d.get("chat_id")
        if chat_id is not None and (type(chat_id) is not int or chat_id >= 0 or link):
            raise ValueError("Выберите одну группу из списка")
        if chat_id is None and not link:
            raise ValueError("Вставьте ссылку или выберите группу")
        if chat_id is not None and chat_id == S().bot_chat_id:
            raise ValueError("Группа уведомлений не может быть источником")
        from .models import NotSent
        try:
            info = await (ctx.tg.add_dialog_source(chat_id) if chat_id is not None
                          else ctx.tg.add_source(link))
        except NotSent as e:
            raise ValueError(e.reason)
        from .config import Source
        if info["chat_id"] == S().bot_chat_id:
            raise ValueError("Группа уведомлений не может быть источником")
        if any(x.chat_id == info["chat_id"] for x in S().sources):
            raise ValueError("Этот источник уже добавлен")
        # A resolved peer ID is sufficient; do not persist a private invitation.
        stable_link = "https://t.me/" + info["username"] if info["username"] else ""
        S().sources.append(Source(id=uuid.uuid4().hex[:8], link=stable_link, title=info["title"], chat_id=info["chat_id"]))
        ctx.settings.save()
        return web.json_response({"title": info["title"]})

    @r.post("/api/sources/{sid}/toggle")
    async def toggle(request):
        for x in S().sources:
            if x.id == request.match_info["sid"]:
                x.enabled = not x.enabled
                ctx.settings.save()
                return web.json_response({"enabled": x.enabled})
        raise web.HTTPNotFound()

    @r.delete("/api/sources/{sid}")
    async def remove(request):
        S().sources = [x for x in S().sources if x.id != request.match_info["sid"]]
        ctx.settings.save()
        return web.json_response({"ok": True})

    # ---- diagnostics
    @r.get("/api/diagnostics")
    async def diagnostics(_):
        rows = ctx.store.latency_rows()
        try:
            rss = int(subprocess.run(["ps", "-o", "rss=", "-p", str(os.getpid())], capture_output=True,
                                     text=True).stdout.strip() or 0) // 1024
        except Exception:
            rss = None
        ru = resource.getrusage(resource.RUSAGE_SELF)
        up = time.time() - ctx.started_at
        return web.json_response({
            "version": __version__, "uptime_s": int(up), "rss_mb": rss,
            "cpu_avg_percent": round((ru.ru_utime + ru.ru_stime) / max(up, 1) * 100, 2),
            "latency_seconds": {
                "publish_to_detect": _lat(rows, "posted_at", "received_at"),
                "analyze": _lat(rows, "received_at", "analyzed_at"),
                "notify": _lat(rows, "analyzed_at", "notified_at"),
                "send_and_confirm": _lat(rows, "sent_at", "confirmed_at"),
                "publish_to_confirmed": _lat(rows, "posted_at", "confirmed_at")},
            "events": ctx.store.recent_events(30)})

    @r.post("/api/quit")
    async def quit_(_):
        ctx.request_quit()
        return web.json_response({"ok": True})

    app.add_routes(r)
    app.router.add_static("/static", STATIC)
    return app
