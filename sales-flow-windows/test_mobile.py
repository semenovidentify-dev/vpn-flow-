"""v4 protocol tests, running exclusively with disconnected fixtures."""
import asyncio
from contextlib import closing
from datetime import datetime, timedelta
import json
from pathlib import Path
import secrets
import sqlite3
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from aiohttp.test_utils import TestClient,TestServer
from test_server import payload
from server import Core, Source, panel
from sf.store import Store
from sf.models import Incoming
from control import ticket
from upgrade import snapshot,check_state,digest


class V4(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.home=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.key=secrets.token_bytes(32)
        self.bot='12345678:'+secrets.token_urlsafe(27)
        self.c=c=Core(self.home,self.key)
        self.addAsyncCleanup(c.close)
        c.logged_in(SimpleNamespace(id=89,username='sample'))
        c.vault.set('bot',self.bot)
        c.s.bot_chat_id=-50
        c.s.sources=[Source(id='a',title='Новости',chat_id=-100),Source(id='b',title='Канал',chat_id=-101)]
        c.s.running=c.engine.running=True
        c.cfg.save()
        c.bot.online=True
        c.bot.call=AsyncMock(return_value={'message_id':7})
        self.http=await self.enterAsyncContext(TestClient(TestServer(panel(c,True))))
        self.proof=payload(self.bot,89)
        self.headers=await self.authorization(self.proof)

    async def authorization(self,raw):
        r=await self.http.post('/api/auth',json={'value':raw})
        self.assertEqual(r.status,200)
        return {'Authorization':'Bearer '+(await r.json())['token']}

    async def post(self,path,status=200,headers=None,**data):
        r=await self.http.post('/api/'+path,json=data,headers=self.headers if headers is None else headers)
        self.assertEqual(r.status,status,(path,status,r.status))
        if status==200:
            self.assertEqual(r.headers.get('Cache-Control'),'no-store')
            return await r.json()

    async def submit(self,n,text=None,source='a'):
        now=time.time()
        return await self.c.accept(Incoming(source,'Новости' if source=='a' else 'Канал',
            -100 if source=='a' else -101,n,text or
            f'Ищу дизайнера. Нужно сделать логотип «Проект {n}» за 20 000 руб. @sample_0{n}',now,now))

    async def test_empty_is_empty_no_public_fixtures(self):
        d=await self.post('dashboard',period=0)
        self.assertEqual((d['recent'],d['orders'],d['replies'],d['stars']),([],0,0,0))
        for filename in ('app.mjs','data.mjs','index.html'):
            r=await self.http.get('/' if filename=='index.html' else '/'+filename)
            raw=await r.text()
            for word in ('anna_demo','class Lab','sessionStorage','учебные заявки','data-mode="demo"'):
                self.assertNotIn(word,raw)

    async def test_feature_routes_owner_only(self):
        for route in ['orders','dashboard','item','journal','preview','mark']:
            await self.post(route,401,headers={})
            await self.post(route,401,headers={'Authorization':'Bearer '+self.c.access.begin(ticket(self.key),False,'',89)})
        for proof in (self.proof,payload(self.bot,90),payload(self.bot,89,500),payload(self.bot,89,-80),
                      payload(self.bot,89)+'&hash=bad',payload(self.bot,89)+'&auth_date=0'):
            await self.post('auth',401,headers={},value=proof)
        self.assertEqual((await self.http.get('/api/state',headers=self.headers)).status,200)
        self.c.access.revoke_mini()
        await self.post('orders',401)

    async def test_cross_origin_and_strict_types(self):
        await self.post('orders',403,headers={**self.headers,'Sec-Fetch-Site':'cross-site'})
        self.c.db.set_kv('menu_url','https://panel.example.org/')
        await self.post('orders',403,headers={**self.headers,'Origin':'https://other.invalid'})
        await self.post('orders',headers={**self.headers,'Origin':'https://panel.example.org'})
        for data in ({'period':True},{'period':5},{'before':2**54},{'query':'a'*161},{'mode':'invalid'},{'cursor':3}):
            await self.post('orders',400,**data)
        await self.post('item',400,id=True)
        await self.post('preview',400,text='')
        await self.post('dashboard',400,period='today')
        await self.post('journal',400,mode='unknown')
        r=await self.http.post('/api/orders',headers={**self.headers,'Content-Type':'application/json'},
                               data=b'{"mode":"star","mode":"all"}')
        self.assertEqual(r.status,400)

    async def test_cards_log_duplicates_and_totals(self):
        self.assertEqual(await self.submit(1),'notified_only')
        self.assertEqual(await self.submit(1),'duplicate')
        self.assertEqual(await self.submit(1,source='b'),'duplicate')
        self.assertEqual(await self.submit(1,source='b'),'duplicate')
        self.assertEqual(await self.submit(4,'В субботу состоится дружеская встреча.'),'rejected')
        d=await self.post('dashboard',period=3)
        self.assertEqual([d['orders'],sum(d['leads']),d['dup'],d['skip']],[1,1,1,1])
        self.assertEqual(d['counts'],{'a':1})
        items=(await self.post('journal'))['items']
        self.assertEqual([x['status'] for x in items],['rejected','duplicate','order'])
        self.assertEqual(items[1]['original'],items[2]['id'])
        self.assertEqual(items[1]['source'],'Канал')
        self.assertEqual(len((await self.post('journal',mode='duplicate'))['items']),1)
        self.assertEqual(self.c.bot.call.await_count,1)

    async def test_manual_actions_no_outreach(self):
        await self.submit(1)
        self.c.bot.call.reset_mock()
        result=await self.post('mark',id=1,field='star',value=True,version=0)
        self.assertTrue(result['star'])
        result=await self.post('mark',id=1,field='replied',value=True,version=1)
        self.assertTrue(result['replied'])
        await self.post('mark',id=1,field='rating',value='no',version=2)
        self.assertEqual((await self.post('dashboard',period=3))['ratings'],[1,1,0])
        self.assertEqual(len((await self.post('orders',mode='reply'))['items']),1)
        self.assertEqual(len((await self.post('orders',mode='open'))['items']),0)
        self.assertIsNone(self.c.db.get_lead(1)['sent_at'])
        await self.post('mark',id=1,field='replied',value=False,version=3)
        self.assertEqual((await self.post('dashboard',period=0))['replies'],0)
        self.c.bot.call.assert_not_called()

    async def test_conflict_idempotent_repeat_and_forbidden_fields(self):
        await self.submit(1)
        other=await self.authorization(payload(self.bot,89))
        v=dict(id=1,field='star',value=True,version=0)
        self.assertEqual(await self.post('mark',**v),await self.post('mark',headers=other,**v))
        await self.post('mark',409,headers=other,**{**v,'value':False})
        for delta in ({'id':False},{'value':1},{'field':'sent_at'},{'version':-1},{'id':-1},{'extra':0}):
            await self.post('mark',400,**{**v,**delta})
        self.assertTrue((await self.post('item',headers=other,id=1))['star'])
        self.c.db.update_lead(1,sent_at=time.time())
        await self.post('mark',400,id=1,field='replied',version=1,value=False)

    async def test_annotation_persists_but_session_not_restored(self):
        await self.submit(1)
        await self.post('mark',id=1,field='star',value=True,version=0)
        await self.c.close()
        restored=Core(self.home,self.key)
        self.addAsyncCleanup(restored.close)
        self.assertTrue(restored.db.single(1)['star'])
        self.assertIsNone(restored.access.begin(self.proof,True,self.bot,89))
        self.assertFalse(restored.access.valid(self.headers['Authorization'],True,89))
        self.assertEqual(len(restored.db.journal({})['items']),1)

    async def test_real_periods_and_full_history_filtering(self):
        old=(datetime.now().replace(hour=12,minute=0,second=0)-timedelta(days=1)).timestamp()
        db=self.c.db
        for i in range(1,132):
            db.claim_lead(str(i),-100,i,dict(status='notified',text='Берёза' if i==1 else 'Текст',
                created_at=old if i==1 else time.time(),source_id='a',contact_json='{"username":"sample_abc"}'))
        await self.post('mark',id=1,field='replied',value=True,version=0)
        await self.post('mark',id=1,field='star',value=True,version=1)
        d=await self.post('dashboard',period=0)
        self.assertEqual((d['orders'],d['replies'],sum(d['answers'])),(130,1,1))
        self.assertEqual((await self.post('dashboard',period=1))['orders'],1)
        for args in ({'mode':'reply','period':0},{'period':1},{'mode':'star'},{'query':'БЕРЕЗА'}):
            self.assertEqual([r['id'] for r in (await self.post('orders',**args))['items']],[1])
        for route in ['orders','journal']:
            ids=[]
            before=0
            for n in range(3):
                result=await self.post(route,before=before)
                before=result['before']
                ids.extend(r['id'] for r in result['items'])
            self.assertEqual((len(ids),len(set(ids)),before),(131,131,0))

    async def test_preview_uses_filters_without_writing(self):
        before=self.c.db.db.total_changes
        ok=await self.post('preview',text='Ищем дизайнера логотипа. Бюджет 18 000 руб. @sample_01')
        no=await self.post('preview',text='#помогу SMM. Ищу новые проекты по дизайну логотипов.')
        self.assertEqual([ok['status'],no['status']],['order','rejected'])
        self.assertEqual(self.c.db.db.total_changes,before)
        self.c.bot.call.assert_not_called()

    async def test_does_not_expose_internal_metadata(self):
        await self.submit(1)
        hidden='DO_NOT_EXPOSE'
        self.c.db.update_lead(1,contact_json=json.dumps({'username':'sample','access_hash':85439247}),
                              note=hidden,draft=hidden)
        for route,body in [('item',{'id':1}),('dashboard',{'period':0}),('orders',{}),('journal',{})]:
            data=json.dumps(await self.post(route,**body))
            for k in (hidden,'85439247',self.bot,'contact_json','chat_id','access_hash'):
                self.assertNotIn(k,data)


class Upgrade(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.home=self.root/'State'
        for name in ('Control','Backups','State'):
            (self.root/name).mkdir()
        (self.root/'Control'/'entry.key').write_bytes(secrets.token_bytes(32))
        self.settings=self.home/'settings.json'
        self.settings.write_text('{"owner_user_id":89,"mode":"search"}',encoding='utf-8')

    def test_backup_check_and_legacy_roundtrip(self):
        legacy=Store(str(self.home/'server.db'))
        legacy.claim_lead('sample',-5,6,dict(status='notified',text='legacy',created_at=time.time()))
        legacy.set_kv('bot_offset','123')
        legacy.set_progress(-5,6)
        legacy.close()
        copy=snapshot(self.root)
        hashes=json.loads((copy/'SHA256.json').read_text())
        self.assertTrue(all(digest(copy/k)==v for k,v in hashes.items()))
        c=Core(self.home,secrets.token_bytes(32))
        try:
            self.assertEqual(c.db.single(1)['text'],'legacy')
            self.assertEqual(c.db.get_progress(-5),6)
            self.assertEqual(c.db.get_kv('bot_offset'),'123')
            c.db.mark(dict(id=1,field='star',value=True,version=0))
        finally:
            asyncio.run(c.close())
        old=Store(str(self.home/'server.db'))
        self.assertEqual(old.get_lead(1)['text'],'legacy')
        old.close()
        with closing(sqlite3.connect(copy/'State'/'server.db')) as db:
            self.assertIsNone(db.execute("SELECT 1 FROM sqlite_master WHERE name='sf_marks'").fetchone())

    def test_fail_closed_missing_owner(self):
        legacy=Store(str(self.home/'server.db'))
        legacy.claim_lead('sample',-5,6,dict(status='notified',created_at=time.time()))
        legacy.close()
        self.settings.unlink()
        with self.assertRaises(ValueError):check_state(self.home)

    def test_partial_backup_does_not_replace_previous(self):
        original=snapshot(self.root)
        before=self.settings.read_bytes()
        with patch('upgrade.shutil.copyfile',side_effect=OSError('disk full')):
            with self.assertRaises(OSError):snapshot(self.root)
        self.assertEqual(before,self.settings.read_bytes())
        self.assertEqual(list((self.root/'Backups').iterdir()),[original])

    def test_damaged_json_and_database_stop_upgrade(self):
        self.settings.write_text('{')
        with self.assertRaises(ValueError):snapshot(self.root)
        self.assertEqual(self.settings.read_text(),'{')
        self.settings.write_text('{}')
        (self.home/'tickets.db').write_bytes(b'invalid')
        with self.assertRaises(sqlite3.DatabaseError):snapshot(self.root)
        self.assertFalse(list((self.root/'Backups').iterdir()))


if __name__=='__main__':
    unittest.main()
