import unittest
import asyncio
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from sf.tgclient import TelegramService
from sf import tgclient

class FakeClient:
    def __init__(self, messages):
        self.messages=messages
        self.calls=[]
    async def iter_messages(self, chat_id, min_id, reverse, limit):
        self.calls.append(min_id)
        for m in [m for m in self.messages if m.id > min_id][:limit]:
            yield m

def msg(i, text="job"):
    return SimpleNamespace(id=i,message=text,post=True,out=False)

class RecoveryTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.source=SimpleNamespace(id="src",chat_id=-1,enabled=True,title="Test")
        self.live=1
        self.recovery=1
        self.running=True
        self.seen=[]
        async def receive(m):
            self.seen.append(m.id)
            return "notified_only"
        self.svc=TelegramService(Path("."),(1,"a"*32),receive,lambda:[self.source],
            lambda cid:self.live,lambda cid,n:setattr(self,"live",n),
            get_recovery=lambda cid:self.recovery,set_recovery=lambda cid,n:setattr(self,"recovery",n),
            is_running=lambda:self.running)
        self.svc.state="online"
        self.svc.client=FakeClient([msg(i) for i in range(2,8)])
        async def convert(m,src,received): return m
        self.svc._to_incoming=convert
    async def test_live_high_water_does_not_skip_history(self):
        self.live=7
        with patch.object(tgclient,"CATCHUP_LIMIT",2):
            await self.svc.catch_up()
        self.assertEqual(self.seen,list(range(2,8)))
        self.assertEqual(self.recovery,7)
        self.assertEqual(self.svc.client.calls,[1,3,5,7])
    async def test_bounded_pass_resumes(self):
        with patch.object(tgclient,"CATCHUP_LIMIT",2),patch.object(tgclient,"CATCHUP_BATCHES",1):
            await self.svc.catch_up()
            self.assertTrue(self.svc._catchup_pending)
            self.assertEqual(self.recovery,3)
            await self.svc.catch_up()
            self.assertEqual(self.recovery,5)
    async def test_failed_message_retried(self):
        original=self.svc.on_message
        async def broken(m):
            if m.id==3: raise RuntimeError("failure")
            return await original(m)
        self.svc.on_message=broken
        await self.svc.catch_up()
        self.assertEqual(self.recovery,2)
        self.assertTrue(self.svc._catchup_pending)
        self.svc.on_message=original
        await self.svc.catch_up()
        self.assertEqual(self.seen,list(range(2,8)))
    async def test_stopped_does_not_advance(self):
        self.running=False
        await self.svc.catch_up()
        self.assertEqual(self.recovery,1)
        self.assertEqual(self.svc.client.calls,[])
    async def test_nontext_advances_checkpoint(self):
        self.svc.client=FakeClient([msg(2,""),msg(3)])
        await self.svc.catch_up()
        self.assertEqual(self.seen,[3])
        self.assertEqual(self.recovery,3)
    async def test_flood_pause_honored(self):
        from telethon import errors
        async def flooded(*a,**kw):
            if False: yield None
            raise errors.FloodWaitError(request=None,capture=60)
        self.svc.client.iter_messages=flooded
        await self.svc.catch_up()
        self.assertTrue(self.svc._catchup_pending)
        self.svc.client=FakeClient([msg(2)])
        await self.svc.catch_up()
        self.assertEqual(self.svc.client.calls,[])
        self.assertEqual(self.recovery,1)

    async def test_live_task_cap_and_cancellation(self):
        gate=asyncio.Event()
        async def hold(*args):
            await gate.wait()
        self.svc._safe_handle=hold
        event=SimpleNamespace(message=msg(2),chat_id=-1)
        with patch.object(tgclient,"MAX_LIVE_TASKS",2):
            for _ in range(10):
                await self.svc._on_new_message(event)
        self.assertEqual(len(self.svc._live_tasks),2)
        self.assertTrue(self.svc._catchup_pending)
        self.assertEqual(self.recovery,1)
        await self.svc.cancel_tasks()
        self.assertEqual(len(self.svc._live_tasks),0)

    async def test_live_failure_schedules_recovery(self):
        async def broken(*args):
            raise RuntimeError("test")
        self.svc.on_message=broken
        await self.svc._safe_handle(msg(2),self.source,0)
        self.assertTrue(self.svc._catchup_pending)

    async def test_stopped_ignores_live_event(self):
        self.running=False
        await self.svc._on_new_message(SimpleNamespace(message=msg(2),chat_id=-1))
        self.assertEqual(len(self.svc._live_tasks),0)
