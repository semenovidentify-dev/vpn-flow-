import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from telethon import types, utils, functions
from sf.tgclient import TelegramService
from sf.models import NotSent

def channel(id, **kw):
    return types.Channel(id=id,title=f"Channel {id}",photo=types.ChatPhotoEmpty(),
        date=datetime.now(timezone.utc),megagroup=True,access_hash=id+100,**kw)

class FakeClient:
    def __init__(self,entities):
        self.entities=entities
        self.calls=[]
    async def iter_dialogs(self,limit):
        self.calls.append(("dialogs",limit))
        for entity in self.entities: yield SimpleNamespace(entity=entity)
    async def get_messages(self,entity,limit):
        self.calls.append(("baseline",entity.id,limit))
        return [SimpleNamespace(id=42)]
    async def __call__(self,request):
        self.calls.append(type(request).__name__)
        if isinstance(request, functions.messages.CheckChatInviteRequest):
            return types.ChatInviteAlready(chat=self.entities[0])
        raise AssertionError("Unexpected join")

class SourcePickerTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.first=channel(101)
        self.protected=channel(102,noforwards=True)
        self.left=channel(103,left=True)
        self.added=[]
        self.progress=[]
        self.svc=TelegramService(Path("."),(1,"a"*32),None,lambda:self.added,
            lambda c:None,lambda c,m:self.progress.append((c,m)))
        self.svc.state="online"
        self.svc.client=FakeClient([self.first,self.protected,self.left,types.User(id=5)])
        self.cid=utils.get_peer_id(self.first)
    async def test_list_only_eligible_no_history(self):
        self.assertEqual(await self.svc.list_member_sources(),[{"chat_id":str(self.cid),"title":"Channel 101"}])
        self.assertEqual(self.svc.client.calls,[("dialogs",500)])
    async def test_member_select_returns_baseline_without_writing(self):
        info=await self.svc.add_member_source(self.cid)
        self.assertEqual(info["last_msg_id"],42)
        self.assertEqual(self.progress,[])
    async def test_duplicate_does_not_read_or_advance(self):
        self.added.append(SimpleNamespace(chat_id=self.cid))
        self.assertEqual(await self.svc.list_member_sources(),[])
        with self.assertRaises(NotSent): await self.svc.add_member_source(self.cid)
        self.assertFalse(any(isinstance(c,tuple) and c[0]=="baseline" for c in self.svc.client.calls))
        self.assertEqual(self.progress,[])
    async def test_private_invite_already_member(self):
        info=await self.svc.add_source("https://t.me/+example")
        self.assertEqual(info["chat_id"],self.cid)
        self.assertIn("CheckChatInviteRequest",self.svc.client.calls)
        self.assertNotIn("ImportChatInviteRequest",self.svc.client.calls)
    async def test_protected_and_unknown_rejected(self):
        for cid in (utils.get_peer_id(self.protected),utils.get_peer_id(self.left),-777):
            with self.assertRaises(NotSent): await self.svc.add_member_source(cid)
    async def test_offline(self):
        self.svc.state="offline"
        with self.assertRaises(NotSent): await self.svc.list_member_sources()
