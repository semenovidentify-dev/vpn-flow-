"""Process wiring: single instance, logging with secret redaction, supervised tasks,
graceful shutdown."""
from __future__ import annotations

import asyncio
import fcntl
import logging
import logging.handlers
import signal
import stat
import socket
import os
import sys
import time
from dataclasses import dataclass, field

from aiohttp import web

from . import service
from .botapi import BotService, redact
from .config import WEB_PORT, Secrets, SettingsManager, home_dir, telegram_api
from .engine import Engine
from .respond import OpenAICompatRefiner
from .store import Store
from .tgclient import TelegramService
from .web import make_app


class _RedactingFormatter(logging.Formatter):
    """Redacts bot tokens in the final text, including tracebacks."""

    def format(self, record: logging.LogRecord) -> str:
        return redact(super().format(record))


def setup_logging(home) -> logging.Logger:
    (home / "logs").mkdir(exist_ok=True)
    h = logging.handlers.RotatingFileHandler(home / "logs" / "salesflow.log", maxBytes=1_000_000,
                                             backupCount=3, encoding="utf-8")
    h.setFormatter(_RedactingFormatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.addHandler(h)
    logging.getLogger("telethon").setLevel(logging.WARNING)
    return logging.getLogger("sf")


@dataclass
class Ctx:
    settings: SettingsManager
    secrets: Secrets
    store: Store
    engine: Engine = None
    tg: TelegramService = None
    bot: BotService = None
    log: logging.Logger = None
    port: int = WEB_PORT
    started_at: float = field(default_factory=time.time)
    quit_event: asyncio.Event = field(default_factory=asyncio.Event)
    tasks: set = field(default_factory=set)

    def spawn(self, coro) -> None:
        t = asyncio.create_task(coro)
        self.tasks.add(t)
        t.add_done_callback(self.tasks.discard)

    def request_quit(self) -> None:
        self.quit_event.set()

    def set_autostart(self, on: bool) -> None:
        service.set_autostart(on)


async def _supervise(name: str, factory, log):
    """Restart a crashing component; never let one failure kill the process."""
    while True:
        try:
            await factory()
            return
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("%s crashed, restarting in 5s", name)
            await asyncio.sleep(5)


async def amain() -> int:
    home = home_dir()
    lock = open(home / "salesflow.lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("Sales Flow уже запущен.")
        return 0
    log = setup_logging(home)
    settings, secrets, store = SettingsManager(home), Secrets(home), Store(str(home / "salesflow.db"))
    ctx = Ctx(settings=settings, secrets=secrets, store=store, log=log)
    S = lambda: settings.settings  # noqa: E731

    class RefinerProxy:  # picks up AI settings live; None-equivalent when disabled
        async def refine(self, text, draft):
            a = S().ai
            return await OpenAICompatRefiner(a.base_url, a.model, secrets.get("ai_api_key")).refine(text, draft)

    async def on_action(action: str, lead_id: int) -> str:
        res = await (ctx.engine.approve(lead_id) if action == "ok" else ctx.engine.skip(lead_id))
        return {"sent": "Отправлено", "skipped": "Пропущено", "already_handled": "Уже обработано",
                "paused": "Пауза", "uncertain": "Неясно, дошло ли — проверьте вручную",
                "skipped_recipient": "Этому человеку уже писали", "send_failed": "Не отправлено",
                "not_sent_retryable": "Не отправлено, можно повторить",
                "flood_wait": "Telegram ограничил отправку"}.get(res, res)

    ctx.bot = BotService(lambda: secrets.get("bot_token"), S, lambda: S().owner_user_id, on_action)

    def on_login(me):
        if S().owner_user_id != me.id:
            S().owner_user_id, S().owner_username = me.id, me.username or ""
            settings.save()

    ctx.tg = TelegramService(
        home, telegram_api(secrets), lambda inc: ctx.engine.handle(inc), lambda: S().sources,
        store.get_progress, store.set_progress, on_login=on_login, on_problem=ctx.bot.problem,
        get_recovery=store.get_recovery, set_recovery=store.set_recovery,
        is_running=lambda: ctx.engine.running)
    ctx.engine = Engine(store, S, notifier=ctx.bot, sender=ctx.tg, refiner=RefinerProxy())
    ctx.engine.running = S().running  # monitoring state survives restarts
    interrupted = ctx.engine.reconcile_startup()  # before HTTP or Telegram workers

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, ctx.request_quit)

    runner = web.AppRunner(make_app(ctx), access_log=None)
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", ctx.port).start()
    # The private directory and existing single-instance lock protect this local
    # IPC endpoint from other OS users and stale sockets after a crash.
    ipc = home / "remote.sock"
    home_stat = home.lstat()
    if not stat.S_ISDIR(home_stat.st_mode) or home_stat.st_uid != os.getuid() or home_stat.st_mode & 0o077:
        raise RuntimeError("Private core directory required for IPC")
    if ipc.exists() or ipc.is_symlink():
        old = ipc.lstat()
        if not stat.S_ISSOCK(old.st_mode) or old.st_uid != os.getuid():
            raise RuntimeError("Unexpected IPC path; refusing to replace it")
        ipc.unlink()
    listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        listener.bind(str(ipc))
        os.chmod(ipc, 0o600)
        listener.listen(32)
        listener.setblocking(False)
        await web.SockSite(runner, listener).start()
    except BaseException:
        listener.close()
        await runner.cleanup()
        raise
    log.info("Sales Flow started, UI on 127.0.0.1:%s", ctx.port)

    async def maintenance():
        store.prune()
        while True:
            await asyncio.sleep(60)
            await ctx.engine.flush_notifications()  # re-sends cards that failed while offline

    recovery = asyncio.create_task(ctx.engine.recover_pending(interrupted))
    workers = [asyncio.create_task(_supervise("telegram", ctx.tg.run, log)),
               asyncio.create_task(_supervise("bot", ctx.bot.run, log)),
               asyncio.create_task(_supervise("maintenance", maintenance, log))]
    await ctx.quit_event.wait()

    log.info("shutting down")
    ctx.engine.running = False  # stop taking new work; persisted flag in settings is untouched
    # Stop accepting HTTP work and let the web runner drain its handlers.
    await runner.cleanup()
    try:
        if stat.S_ISSOCK(ipc.lstat().st_mode): ipc.unlink()
    except FileNotFoundError:
        pass
    recovery.cancel()
    for w in workers:
        w.cancel()
    await asyncio.gather(recovery, *workers, return_exceptions=True)
    await ctx.tg.cancel_tasks()
    pending = list(ctx.tasks)
    for task in pending:
        task.cancel()
    if pending:
        await asyncio.gather(*pending, return_exceptions=True)
    # Interrupted sends retain their reservation and are reconciled on startup.
    store.close()
    return 0


def main() -> int:
    return asyncio.run(amain())
