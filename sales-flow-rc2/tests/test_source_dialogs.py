"""Private-feed selection regression tests; fake Telegram transport, no account."""
import sys
import tempfile
import types as pytypes
import unittest
from pathlib import Path
from unittest.mock import patch, AsyncMock

from aiohttp.test_utils import TestClient, TestServer

from sf.config import Secrets, SettingsManager, Source
from sf.tgclient import TelegramService
from sf.web import make_app


class Chat:
    def __init__(self, id=-42, title="Private group", **kw):
        self.id, self.title = id, title
        self.__dict__.update(kw)


class Channel(Chat):
    broadcast = True
    username = None


class User:
    id = 42


class InviteAlready:
    def __init__(self, chat):
        self.chat = chat


class Check:
    def __init__(self, hash):
        self.hash = hash


class Import(Check):
    pass


class Join:
    def __init__(self, channel):
        self.channel = channel


class FakeTelegram:
    def __init__(self, entities):
        self.entities = entities
        self.requests = []
        self.reads = []
        self.results = []

    async def iter_dialogs(self, **kw):
        assert kw == {"ignore_migrated": True}
        for e in self.entities:
            yield pytypes.SimpleNamespace(entity=e)

    async def __call__(self, req):
        self.requests.append(req)
        result = self.results.pop(0)
        if isinstance(result, Exception):
            raise result
        return result

    async def get_messages(self, entity, limit):
        self.reads.append((entity.id, limit))
        return [pytypes.SimpleNamespace(id=77)]


ERRORS = pytypes.SimpleNamespace(**{
    name: type(name, (Exception,), {}) for name in (
        "UsernameNotOccupiedError", "InviteHashInvalidError", "InviteHashExpiredError",
        "ChannelPrivateError", "FloodWaitError", "InviteRequestSentError",
        "UserAlreadyParticipantError")
})
TG = pytypes.SimpleNamespace(
    types=pytypes.SimpleNamespace(Chat=Chat, Channel=Channel, User=User,
                                  ChatInviteAlready=InviteAlready),
    errors=ERRORS,
    functions=pytypes.SimpleNamespace(messages=pytypes.SimpleNamespace(
        CheckChatInviteRequest=Check, ImportChatInviteRequest=Import),
        channels=pytypes.SimpleNamespace(JoinChannelRequest=Join)),
    utils=pytypes.SimpleNamespace(get_peer_id=lambda e: e.id))


class SourceDialogTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.patcher = patch.dict(sys.modules, {"telethon": TG})
        self.patcher.start()
        self.addCleanup(self.patcher.stop)
        self.sources = []
        self.progress = {}
        self.svc = TelegramService(Path("."), (1, "x"), AsyncMock(),
                                   lambda: self.sources, self.progress.get,
                                   self.progress.__setitem__)
        self.svc.state = "online"
        self.group = Chat()
        self.channel = Channel(-10066, "Private channel")
        self.protected = Channel(-10077, "Protected", noforwards=True)
        self.tg = FakeTelegram([User(), self.group, self.channel, self.protected,
                                Chat(-88, "Left", left=True), Chat(-89, "Migrated", migrated_to=True)])
        self.svc.client = self.tg

    async def test_list_only_member_sources_not_added_or_restricted(self):
        self.sources.append(Source(chat_id=-42))
        self.assertEqual(await self.svc.list_source_dialogs(), [
            {"chat_id": -10066, "title": "Private channel", "kind": "channel"}])
        self.assertEqual(self.tg.requests, [])
        self.assertEqual(self.tg.reads, [])

    async def test_select_private_group_no_join_no_history(self):
        info = await self.svc.add_dialog_source(-42)
        self.assertEqual(info, {"chat_id": -42, "title": "Private group", "username": ""})
        self.assertEqual(self.progress, {-42: 77})
        self.assertEqual(self.tg.reads, [(-42, 1)])
        self.assertEqual(self.tg.requests, [])

    async def test_reject_unknown_left_protected_and_person(self):
        for cid in [-10077, -88, -89, -999, 42]:
            with self.assertRaises(ValueError):
                await self.svc.add_dialog_source(cid)
        self.assertEqual(self.tg.reads, [])

    async def test_already_joined_invite_no_import(self):
        self.tg.results = [InviteAlready(self.channel)]
        info = await self.svc.add_source("https://t.me/+AbC_def-1")
        self.assertEqual(info["chat_id"], -10066)
        self.assertEqual([type(r) for r in self.tg.requests], [Check])

    async def test_invite_new_member_and_race(self):
        self.tg.results = [object(), pytypes.SimpleNamespace(chats=[self.channel])]
        self.assertEqual((await self.svc.add_source("https://t.me/joinchat/AbCd"))["chat_id"], -10066)
        self.tg.results = [object(), ERRORS.UserAlreadyParticipantError(), InviteAlready(self.channel)]
        self.assertEqual((await self.svc.add_source("https://t.me/+AbCd"))["chat_id"], -10066)

    async def test_invite_needs_approval(self):
        self.tg.results = [object(), ERRORS.InviteRequestSentError()]
        with self.assertRaisesRegex(ValueError, "одобрения"):
            await self.svc.add_source("https://t.me/+AbCd")
        self.assertEqual(self.progress, {})

    async def test_duplicate_does_not_reset_progress(self):
        self.sources.append(Source(chat_id=-42))
        self.progress[-42] = 4
        with self.assertRaisesRegex(ValueError, "уже добавлен"):
            await self.svc.add_dialog_source(-42)
        self.assertEqual(self.progress[-42], 4)
        self.assertEqual(self.tg.reads, [])

    async def test_restricted_messages_are_not_delivered(self):
        for msg in (pytypes.SimpleNamespace(chat=self.protected),
                    pytypes.SimpleNamespace(chat=self.channel, noforwards=True)):
            await self.svc._safe_handle(msg, Source(chat_id=-10066), 1)
        self.svc.on_message.assert_not_awaited()

    async def test_web_selection_validation_and_cookie(self):
        with tempfile.TemporaryDirectory() as d:
            sec = Secrets(Path(d))
            settings = SettingsManager(Path(d))
            settings.settings.bot_chat_id = -42
            ctx = pytypes.SimpleNamespace(secrets=sec, settings=settings, port=47822,
                                          tg=self.svc)
            async with TestClient(TestServer(make_app(ctx))) as client:
                host = {"Host": "127.0.0.1:47822"}
                denied = await client.get("/api/source-dialogs", headers=host)
                self.assertEqual(denied.status, 403)
                headers = {**host, "Cookie": "sf_token=" + sec.web_token()}
                response = await client.get("/api/source-dialogs", headers=headers)
                self.assertEqual(response.status, 200)
                self.assertEqual([c["chat_id"] for c in (await response.json())["chats"]], [-10066])
                for data in ({"chat_id": -42}, {"chat_id": 42}, {"chat_id": "-10066"},
                             {"chat_id": -10066, "link": "https://t.me/test"}):
                    res = await client.post("/api/sources", json=data, headers=headers)
                    self.assertEqual(res.status, 400)
                res = await client.post("/api/sources", json={"chat_id": -10066}, headers=headers)
                self.assertEqual(res.status, 200)
                self.assertEqual(settings.settings.sources[0].chat_id, -10066)
                self.assertEqual(settings.settings.sources[0].link, "")
                self.assertTrue(settings.settings.sources[0].enabled)
