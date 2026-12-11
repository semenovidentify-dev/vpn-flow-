"""Offline checks for Android-only security hardening."""
import asyncio
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
import native_entry as n
from sf.botapi import BotService
from sf.config import Secrets
from sf.respond import OpenAICompatRefiner

class SecurityTests(unittest.IsolatedAsyncioTestCase):
    async def test_group_discovery_only_owner(self):
        bot=BotService(lambda:"test",lambda:SimpleNamespace(),lambda:7,AsyncMock())
        bot.call=AsyncMock()
        bot.username="TestBot"
        group={"id":-123,"type":"supergroup","title":"test"}
        for update in ({"my_chat_member":{"chat":group}},
                       {"message":{"chat":group,"from":{"id":8},"text":"/start"}},
                       {"message":{"chat":group,"from":{"id":7},"text":"/starter"}},
                       {"message":{"chat":group,"from":{"id":7},"sender_chat":group,"text":"/start"}}):
            await bot._handle(update)
        self.assertFalse(bot.chats)
        bot.call.assert_not_awaited()
        await bot._handle({"message":{"chat":group,"from":{"id":7},"text":"/start@TestBot"}})
        self.assertIn(-123,bot.chats)
        bot.call.assert_awaited_once()

    async def test_callback_denies_other_user(self):
        action=AsyncMock()
        bot=BotService(lambda:"test",lambda:SimpleNamespace(bot_chat_id=-123),lambda:7,action)
        bot.call=AsyncMock()
        await bot._callback({"id":"c","from":{"id":8},"message":{"chat":{"id":-123}},"data":"ok:1"})
        action.assert_not_awaited()

    async def test_ai_rejects_plaintext_and_credentials(self):
        for url in ("http://example.test","https://user:pass@example.test","https://example.test/?x=1"):
            with self.assertRaises(ValueError):
                await OpenAICompatRefiner(url,"m","secret").refine("lead","draft")

    async def test_atomic_api_reset_preserves_other_keys(self):
        with tempfile.TemporaryDirectory() as d:
            s=Secrets(Path(d))
            s.set("bot_token","test")
            s.set_tg_api(123,"a"*32)
            self.assertEqual(Secrets(Path(d)).get("tg_api_id"),"123")
            s.clear_tg_api()
            reopened=Secrets(Path(d))
            self.assertFalse(reopened.get("tg_api_id"))
            self.assertFalse(reopened.get("tg_api_hash"))
            self.assertEqual(reopened.get("bot_token"),"test")

    async def test_reset_denied_for_existing_account(self):
        ctx=SimpleNamespace(settings=SimpleNamespace(settings=SimpleNamespace(owner_user_id=7,running=False)),tg=SimpleNamespace(me=None,state="need_login"),engine=SimpleNamespace(running=False),secrets=Mock())
        with self.assertRaises(ValueError):n.reset_api_keys(ctx)
        ctx.secrets.clear_tg_api.assert_not_called()

if __name__=="__main__":unittest.main(verbosity=2)
