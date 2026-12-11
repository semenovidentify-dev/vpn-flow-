"""Regression tests for the defects found in the independent review of rc1."""
import asyncio
import os
import plistlib
import tempfile
import unittest
from pathlib import Path

from sf.botapi import BotService
from sf.config import Secrets, Settings, telegram_api


class LaunchdTests(unittest.TestCase):
    def test_keepalive_restarts_only_after_crash(self):
        with tempfile.TemporaryDirectory() as d:
            os.environ["SALESFLOW_HOME"] = d
            try:
                from sf import service
                data = plistlib.loads(service._plist_bytes())
            finally:
                del os.environ["SALESFLOW_HOME"]
        # unconditional KeepAlive=True would resurrect the service after "Stop"
        self.assertEqual(data["KeepAlive"], {"SuccessfulExit": False})
        self.assertEqual(data["Label"], "app.salesflow.serverlab.daemon")


class BotAuthTests(unittest.IsolatedAsyncioTestCase):
    def make(self, owner):
        s = Settings()
        s.bot_chat_id = -100
        self.calls, self.actions = [], []

        async def on_action(action, lead_id):
            self.actions.append((action, lead_id))
            return "Отправлено"

        bot = BotService(lambda: "tok", lambda: s, lambda: owner, on_action)

        async def fake_call(method, params=None, **kw):
            self.calls.append(method)
            return {}
        bot.call = fake_call
        return bot

    @staticmethod
    def cb(user_id, chat_id=-100, data="ok:7"):
        return {"id": "1", "from": {"id": user_id}, "data": data,
                "message": {"chat": {"id": chat_id}, "message_id": 5}}

    async def test_unknown_owner_fails_closed(self):
        bot = self.make(owner=0)
        await bot._callback(self.cb(42))
        self.assertEqual(self.actions, [])

    async def test_other_user_rejected(self):
        bot = self.make(owner=1)
        await bot._callback(self.cb(2))
        self.assertEqual(self.actions, [])

    async def test_other_chat_rejected(self):
        bot = self.make(owner=1)
        await bot._callback(self.cb(1, chat_id=-999))
        self.assertEqual(self.actions, [])

    async def test_owner_accepted(self):
        bot = self.make(owner=1)
        await bot._callback(self.cb(1))
        self.assertEqual(self.actions, [("ok", 7)])

    async def test_garbage_callback_data_ignored(self):
        bot = self.make(owner=1)
        await bot._callback(self.cb(1, data="ok:7; DROP"))
        self.assertEqual(self.actions, [])


class ApiKeysTests(unittest.TestCase):
    def test_priority_and_local_entry(self):
        for k in ("SALESFLOW_TG_API_ID", "SALESFLOW_TG_API_HASH"):
            os.environ.pop(k, None)
        with tempfile.TemporaryDirectory() as d:
            sec = Secrets(Path(d))
            self.assertIsNone(telegram_api(sec))  # no keys anywhere -> UI asks once
            sec.set("tg_api_id", "12345"); sec.set("tg_api_hash", "a" * 32)
            self.assertEqual(telegram_api(sec), (12345, "a" * 32))
            os.environ["SALESFLOW_TG_API_ID"], os.environ["SALESFLOW_TG_API_HASH"] = "999", "b" * 32
            try:
                self.assertEqual(telegram_api(sec), (999, "b" * 32))  # env wins
            finally:
                del os.environ["SALESFLOW_TG_API_ID"], os.environ["SALESFLOW_TG_API_HASH"]


class TelegramNoApiTests(unittest.IsolatedAsyncioTestCase):
    async def test_waits_for_keys_then_proceeds(self):
        from sf.tgclient import TelegramService
        svc = TelegramService(Path("."), None, None, lambda: [], lambda c: None, lambda c, m: None)
        self.assertEqual(svc.state, "no_api")
        started = []

        async def fake_session():
            started.append(svc.api)
            raise asyncio.CancelledError()
        svc._session = fake_session
        task = asyncio.create_task(svc.run())
        await asyncio.sleep(0.05)
        self.assertEqual(started, [])          # still waiting for keys
        svc.set_api((1, "c" * 32))
        with self.assertRaises(asyncio.CancelledError):
            await asyncio.wait_for(task, 1)
        self.assertEqual(started, [(1, "c" * 32)])


if __name__ == "__main__":
    unittest.main()
