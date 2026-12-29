import asyncio
import hashlib
import hmac
import json
import secrets
from tempfile import TemporaryDirectory
from pathlib import Path
import time
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock
from urllib.parse import urlencode

from aiohttp.test_utils import TestClient, TestServer
from control import ticket, sign, mini_identity
from server import Core, panel, LOCAL, Problem, Source
from sf.botapi import BotApiRejected
from sf.models import Incoming


def payload(bot, uid, age=0):
    data={'user':json.dumps({'id':uid,'first_name':'Тест'}),'auth_date':str(int(time.time())-age),
          'query_id':secrets.token_urlsafe(16),'signature':'test-value'}
    signed='\n'.join(k+'='+v for k,v in sorted(data.items()))
    key=hmac.new(b'WebAppData',bot.encode(),hashlib.sha256).digest()
    data['hash']=hmac.new(key,signed.encode(),hashlib.sha256).hexdigest()
    return urlencode(data)


class Suite(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.dir=TemporaryDirectory()
        self.key=secrets.token_bytes(32)
        self.token='12345678:'+secrets.token_urlsafe(28)
        self.c=Core(Path(self.dir.name),self.key)
        self.c.logged_in(SimpleNamespace(id=89,username='sample'))
        self.c.vault.set('bot',self.token)
        self.c.s.bot_chat_id=-50
        self.c.s.bot_chat_title='test'
        self.c.s.sources=[Source(id='a',title='test source',chat_id=-100)]
        self.c.cfg.save()
        self.c.bot.call=AsyncMock(return_value={'message_id':7})
        self.c.bot.online=True
        self.local=TestClient(TestServer(panel(self.c)),headers={'Host':'127.0.0.1:'+str(LOCAL)})
        self.mini=TestClient(TestServer(panel(self.c,True)))
        await self.local.start_server()
        await self.mini.start_server()

    async def asyncTearDown(self):
        await self.mini.close()
        await self.local.close()
        await self.c.close()
        self.dir.cleanup()

    async def headers(self, app, value):
        res=await app.post('/api/auth',json={'value':value})
        self.assertEqual(res.status,200)
        return {'Authorization':'Bearer '+(await res.json())['token']}

    async def test_stale_controls_across_two_panels(self):
        phone=await self.headers(self.mini,payload(self.token,89))
        pc=await self.headers(self.local,ticket(self.key))
        self.assertFalse(self.c.s.running)
        r=await self.local.post('/api/run',headers=pc,json=dict(previous=False,running=True))
        self.assertEqual(r.status,200)
        r=await self.mini.post('/api/run',headers=phone,json=dict(previous=False,running=True))
        self.assertEqual(r.status,409)
        self.assertTrue(self.c.s.running)
        change=dict(id='a',previous=True,enabled=False)
        r=await self.local.post('/api/source',headers=pc,json=change)
        self.assertEqual(r.status,200)
        r=await self.mini.post('/api/source',headers=phone,json=change)
        self.assertEqual(r.status,409)
        self.assertFalse(self.c.s.sources[0].enabled)
        self.assertFalse(self.c.s.running)
        for client,headers in [(self.mini,phone),(self.local,pc)]:
            data=await (await client.get('/api/state',headers=headers)).json()
            self.assertFalse(data['running'])
            self.assertFalse(data['sources'][0]['enabled'])

    async def test_session_lost_while_waiting_for_setup(self):
        pc=await self.headers(self.local,ticket(self.key))
        entered=asyncio.Event()
        class Pending(asyncio.Lock):
            async def __aenter__(lock):
                entered.set()
                return await super().__aenter__()
        lock=self.c.setup_lock=Pending()
        await lock.acquire()
        request=asyncio.ensure_future(self.local.post('/api/setup',headers=pc,json=dict(action='remove',id='a')))
        try:
            await asyncio.wait_for(entered.wait(),3)
            self.c.access.sessions.clear()
        finally:
            lock.release()
        self.assertEqual((await request).status,401)
        self.assertEqual([s.id for s in self.c.s.sources],['a'])

    async def test_second_password_cannot_replace_the_first(self):
        reader=self.c.reader
        reader.state='need_password'
        reader._pw_future=asyncio.get_running_loop().create_future()
        await self.c.setup(dict(action='password',password='first'))
        self.assertTrue(self.c.state(False)['checkingPassword'])
        with self.assertRaises(Problem):
            await self.c.setup(dict(action='password',password='second'))
        self.assertEqual(reader._pw_future.result(),'first')

    async def test_host_origin_and_proof(self):
        r=await self.local.get('/',headers={'Host':'wrong.local'})
        self.assertEqual(r.status,403)
        self.assertEqual((await self.local.post('/api/auth',json={},headers={'Origin':'https://other.invalid'})).status,403)
        nonce=secrets.token_hex(24)
        self.assertEqual(await (await self.local.get('/proof/'+nonce)).text(),sign(self.key,'server:'+nonce))
        self.assertEqual((await self.mini.get('/proof/'+nonce)).status,404)
        self.assertEqual((await self.local.get('/api/state')).status,401)
        self.assertNotIn('telegram.org',await (await self.local.get('/')).text())
        self.assertIn('telegram-web-app.js',await (await self.mini.get('/')).text())

    async def test_static_assets(self):
        for app in [self.local,self.mini]:
            js = '/app.js' if app is self.local else '/app.mjs'
            other = '/app.mjs' if app is self.local else '/app.js'
            self.assertEqual((await app.get(other)).status,404)
            self.assertIn(js[1:], await (await app.get('/')).text())
            for path,mime in [(js,'application/javascript'),('/style.css','text/css'),
                              ('/icon.svg','image/svg+xml'),('/favicon.ico','image/svg+xml')]:
                resp=await app.get(path)
                self.assertEqual(resp.status,200)
                self.assertEqual(resp.content_type,mime)
                self.assertGreater(len(await resp.read()),120)
            self.assertEqual((await app.get('/secrets.json')).status,404)

    async def test_sessions_do_not_cross(self):
        local=ticket(self.key)
        auth=payload(self.token,89)
        for app,good,bad,other in [(self.local,local,auth,self.mini),(self.mini,auth,local,self.local)]:
            self.assertEqual((await app.post('/api/auth',json={'value':bad})).status,401)
            headers=await self.headers(app,good)
            self.assertEqual((await app.post('/api/auth',json={'value':good})).status,401)
            self.assertEqual((await other.get('/api/state',headers=headers)).status,401)

    async def test_mini_authorization(self):
        for val in [payload(self.token,90),payload(self.token,89,320),payload(self.token,89,-40),
                    payload('different',89),payload(self.token,89)+'&user=bad',None]:
            self.assertIsNone(mini_identity(val,self.token,89))
        headers=await self.headers(self.mini,payload(self.token,89))
        data=await (await self.mini.get('/api/state',headers=headers)).json()
        self.assertNotIn('username',data)
        self.assertNotIn(self.token,str(data))
        self.assertNotIn('groups',data)
        self.assertEqual((await self.mini.post('/api/setup',json={'action':'list'},headers=headers)).status,404)
        self.assertEqual((await self.mini.get('/api/qr',headers=headers)).status,404)
        self.c.s.owner_user_id=90
        self.assertEqual((await self.mini.get('/api/state',headers=headers)).status,401)

    async def test_toggle(self):
        h=await self.headers(self.mini,payload(self.token,89))
        async def post(path,**data):
            return await self.mini.post('/api/'+path,json=data,headers=h)
        self.assertEqual((await post('run',running='false')).status,400)
        self.assertTrue((await (await post('run',running=True,mode='auto')).json())['running'])
        self.assertEqual(self.c.s.mode,'search')
        self.assertIsNone(self.c.engine.sender)
        self.assertFalse((await (await post('source',id='a',enabled=False)).json())['running'])
        self.assertEqual((await post('run',running=True)).status,400)

    async def test_restart(self):
        value=ticket(self.key)
        await self.headers(self.local,value)
        self.c.set_running(True)
        other=Core(Path(self.dir.name),self.key)
        try:
            self.assertTrue(other.engine.running)
            self.assertFalse(other.access.begin(value,False,None,None))
            self.assertEqual(other.s.mode,'search')
        finally:
            await other.close()

    async def test_no_outreach_duplicate_or_disabled(self):
        now=time.time()
        inc=Incoming('a','Тест',-100,1,'Ищу графического дизайнера. Нужно разработать логотип для компании. Бюджет 15 000 рублей. @sampleuser',now,now)
        self.assertEqual(await self.c.accept(inc),'not_running')
        self.c.set_running(True)
        self.assertEqual(await self.c.accept(inc),'notified_only')
        self.assertEqual(await self.c.accept(inc),'duplicate')
        self.c.s.sources.append(Source(id='b',title='test 2',chat_id=-101))
        inc.source_id,inc.chat_id,inc.msg_id='b',-101,2
        self.assertEqual(await self.c.accept(inc),'duplicate')
        self.c.switch({'id':'b','enabled':False})
        self.assertIsNone(await self.c.accept(inc))
        self.c.bot.call.assert_awaited_once()
        params=self.c.bot.call.await_args.args[1]
        self.assertNotIn('reply_markup',params)
        self.assertEqual(params['chat_id'],-50)
        self.assertEqual(self.c.state(True)['today'],1)

    async def test_overlapping_retry(self):
        now=time.time()
        inc=Incoming('a','Test',-100,4,'Ищу дизайнера, нужен логотип компании. Бюджет 15000 рублей.',now,now)
        self.c.set_running(True)
        waiting=asyncio.Event()
        async def slow(*args):
            await waiting.wait()
            return {'message_id':1}
        self.c.bot.call.side_effect=slow
        task=asyncio.create_task(self.c.accept(inc))
        await asyncio.sleep(.01)
        await asyncio.wait_for(self.c.engine.flush_notifications(),1)
        waiting.set()
        await task
        self.c.bot.call.assert_awaited_once()

    async def test_commands(self):
        msg={'chat':{'id':89,'type':'private'},'from':{'id':89},'text':'/resume','date':time.time()}
        for fields in [{'from':{'id':90}},{'chat':{'id':-1,'type':'group'}},{'date':0},
                       {'sender_chat':{'id':-5}},{'text':'/resume@otherbot'},{'forward_origin':{'type':'user'}}]:
            await self.c.bot.process(msg|fields)
            self.assertFalse(self.c.engine.running)
        self.c.bot.call.assert_not_awaited()
        await self.c.bot.process(msg)
        self.assertTrue(self.c.engine.running)
        await self.c.bot.process(msg|{'text':'/pause'})
        self.assertFalse(self.c.engine.running)

    async def test_group_discovery(self):
        self.c.s.bot_chat_id=0
        self.c.bot.username='MyBot'
        self.c.bot.online=True
        msg={'chat':{'id':-51,'type':'supergroup','title':'Notes'},'from':{'id':89},
             'text':'/start@MyBot','date':time.time()}
        await self.c.bot.process(msg|{'from':{'id':88}})
        self.assertFalse(self.c.bot.chats)
        await self.c.bot.process(msg)
        await self.c.setup({'action':'group','id':-51})
        self.assertEqual(self.c.s.bot_chat_id,-51)
        self.c.reader.list_source_dialogs=AsyncMock(return_value=[{'chat_id':-51},{'chat_id':-52}])
        self.assertEqual((await self.c.setup({'action':'list'}))['dialogs'],[{'chat_id':-52}])
        with self.assertRaises(Problem):
            await self.c.setup({'action':'add','id':-51})

    async def test_menu_private_only(self):
        self.c.bot.online=True
        for bad in ['http://example.org','https://example.org/path','https://127.0.0.1:47824',
                    'https://x@other.org','https://other.org?foo','https://bad-.org']:
            with self.assertRaises(Problem):
                await self.c.setup(dict(action='menu',url=bad))
        self.c.bot.call.assert_not_awaited()
        await self.c.setup(dict(action='menu',url='https://sales.example.org'))
        self.c.bot.call.assert_awaited_once_with('setChatMenuButton',{'chat_id':89,'menu_button':{
            'type':'web_app','text':'Sales Flow','web_app':{'url':'https://sales.example.org/'}}})
        self.assertNotIn('menu',self.c.state(True))
        await self.c.configure_menu('')
        self.assertEqual(self.c.bot.call.await_args.args[1],{'chat_id':89,'menu_button':{'type':'default'}})

    async def test_no_webhook_deletion(self):
        self.c.bot.call.side_effect=[{'username':'mock'},{'url':'https://webhook.invalid'}]
        with self.assertRaises(Problem):
            await self.c.bot.check(self.token)
        self.assertEqual([x.args[0] for x in self.c.bot.call.await_args_list],['getMe','getWebhookInfo'])

    async def test_catch_up_after_more_than_100_posts(self):
        reader=self.c.reader
        self.c.engine.running=True
        reader.state='online'
        self.c.db.set_progress(-100, 8)
        now=time.time()
        rows=[SimpleNamespace(id=i,date=SimpleNamespace(timestamp=lambda:now),message='order',post=True)
              for i in range(165,8,-1)]
        rows[1].message=''
        async def history(chat_id, min_id, limit):
            self.assertEqual((chat_id,min_id),(-100,8))
            for m in rows[:limit]:
                yield m
        seen=[]
        reader.client=SimpleNamespace(iter_messages=history)
        async def convert(msg, src, received):
            return msg.id if msg.id!=12 else None
        async def accept(msg):
            seen.append(msg)
            self.c.db.set_progress(-100,msg)
        reader._to_incoming=convert
        reader.on_message=accept
        await reader.catch_up()
        self.assertEqual(seen,[i for i in range(9,166) if i not in (12,164)])
        self.assertEqual(self.c.db.get_progress(-100),165)
        self.assertFalse(reader.problems)

    async def test_paused_or_interrupted_catch_up(self):
        reader=self.c.reader
        reader.state='online'
        self.c.db.set_progress(-100, 8)
        async def broken(*args,**kwargs):
            raise OSError()
            yield
        reader.client=SimpleNamespace(iter_messages=broken)
        await reader.catch_up()
        self.assertFalse(reader.problems)
        self.c.engine.running=True
        await reader.catch_up()
        self.assertEqual(self.c.db.get_progress(-100),8)
        self.assertTrue(self.c.state(True)['sources'][0]['warning'])

    async def test_delivery_check_scoped_to_desktop_group(self):
        self.c.bot.online=True
        desktop=await self.headers(self.local,ticket(self.key))
        h=await self.headers(self.mini,payload(self.token,89))
        request=dict(action='test',chat_id=-999)
        self.assertEqual((await self.mini.post('/api/setup',json=request,headers=h)).status,404)
        self.c.bot.call.assert_not_awaited()
        self.assertEqual((await self.local.post('/api/setup',json=request,headers=desktop)).status,200)
        self.assertEqual(self.c.bot.call.await_args.args[1]['chat_id'],-50)
        self.assertEqual(self.c.state(False)['total'],0)
        self.assertEqual((await self.local.post('/api/setup',json=request,headers=desktop)).status,400)
        self.c.bot.call.assert_awaited_once()

    async def test_show_failed_delivery_and_previous_timestamp(self):
        self.c.set_running(True)
        now=time.time()
        for idx,name in enumerate(['Парус','Север']):
            if idx:
                self.c.bot.call.side_effect=BotApiRejected('fixture: temporary rejection')
            inc=Incoming('a','Тест',-100,idx+1,'Ищу дизайнера. Нужен логотип для компании '+name+
                         '. Бюджет 15000 рублей.',now,now)
            self.assertEqual(await self.c.accept(inc),'notified_only')
        state=self.c.state(False)
        self.assertIsNotNone(state['last'])
        self.assertEqual(state['failed'],1)
        self.assertTrue(state['issue'])
        self.c.bot.call.side_effect=None
        row=self.c.db.db.execute('SELECT id FROM leads WHERE notified_at IS NULL').fetchone()
        self.c.db.set_kv('pc_notify:'+str(row['id']),'retry:0')
        await self.c.engine.flush_notifications()
        self.assertFalse(self.c.state(False)['failed'])

    async def test_offline_queue_retries_definite_failures_beyond_five(self):
        self.c.bot.online=False
        self.c.set_running(True)
        now=[time.time()]
        self.c.engine.clock=lambda: now[0]
        inc=Incoming('a','Тест',-100,10,'Ищу дизайнера. Нужен логотип компании Маяк. Бюджет 15000 рублей.',now[0],now[0])
        self.assertEqual(await self.c.accept(inc),'notified_only')
        row=self.c.db.db.execute('SELECT id,notify_tries,notified_at FROM leads').fetchone()
        lead_id=row['id']
        self.assertEqual(row['notify_tries'],0)
        self.assertIsNone(row['notified_at'])
        self.c.bot.call.assert_not_awaited()
        self.c.bot.online=True
        self.c.bot.call.side_effect=BotApiRejected('fixture: rejected')
        for tries in range(1,8):
            await self.c.engine.flush_notifications()
            self.assertEqual(self.c.db.get_lead(lead_id)['notify_tries'],tries)
            retry_at=float(self.c.engine._marker(lead_id).split(':')[1])
            self.assertGreater(retry_at,now[0])
            self.assertLessEqual(retry_at-now[0],300)
            await self.c.engine.flush_notifications()
            self.assertEqual(self.c.bot.call.await_count,tries)
            now[0]=retry_at+1
        self.c.bot.call.side_effect=None
        await self.c.engine.flush_notifications()
        self.assertIsNotNone(self.c.db.get_lead(lead_id)['notified_at'])
        await self.c.engine.flush_notifications()
        self.assertEqual(self.c.bot.call.await_count,8)

    async def test_uncertain_notification_never_replayed_after_restart(self):
        self.c.set_running(True)
        now=time.time()
        self.c.bot.call.side_effect=TimeoutError()
        inc=Incoming('a','Тест',-100,11,'Ищу дизайнера. Нужен логотип компании Берег. Бюджет 15000 рублей.',now,now)
        self.assertEqual(await self.c.accept(inc),'notified_only')
        row=self.c.db.db.execute('SELECT id FROM leads').fetchone()
        self.assertEqual(self.c.engine._marker(row['id']),'uncertain')
        await self.c.engine.flush_notifications()
        self.c.bot.call.assert_awaited_once()
        # Simulate a process kill after send intent but before response was persisted.
        self.c.engine._set_marker(row['id'],'inflight')
        other=Core(Path(self.dir.name),self.key)
        try:
            other.bot.online=True
            other.bot.call=AsyncMock(return_value={'message_id':8})
            await other.engine.recover()
            self.assertEqual(other.engine._marker(row['id']),'uncertain')
            await other.engine.flush_notifications()
            other.bot.call.assert_not_awaited()
            self.assertIn('неизвестен',other.state(False)['issue'])
        finally:
            await other.close()

    async def test_reconnect_catchup_precedes_live_cursor(self):
        reader=self.c.reader
        reader.state='online'
        self.c.engine.running=True
        src=self.c.s.sources[0]
        self.c.db.set_progress(src.chat_id,10)
        entered,release=asyncio.Event(),asyncio.Event()
        seen=[]
        def msg(i):
            return SimpleNamespace(id=i,date=SimpleNamespace(timestamp=lambda:time.time()),
                                   message='fixture',post=True,out=False)
        async def history(*args,**kwargs):
            entered.set()
            await release.wait()
            yield msg(11)
        reader.client=SimpleNamespace(iter_messages=history)
        async def convert(m,source,received):
            return m.id
        async def accept(i):
            seen.append(i)
            self.c.db.set_progress(src.chat_id,i)
        reader._to_incoming=convert
        reader.on_message=accept
        reader.defer_live()
        restore=asyncio.create_task(reader.catch_up())
        await entered.wait()
        live=asyncio.create_task(reader._safe_handle(msg(12),src,time.time()))
        try:
            await asyncio.sleep(.01)
            self.assertEqual(seen,[])
            self.assertEqual(self.c.db.get_progress(src.chat_id),10)
        finally:
            release.set()
            await asyncio.gather(restore,live)
        self.assertEqual(seen,[11,12])
        self.assertEqual(self.c.db.get_progress(src.chat_id),12)

    async def test_failed_live_source_preserves_cursor_until_retry(self):
        reader=self.c.reader
        reader.state='online'
        self.c.engine.running=True
        src=self.c.s.sources[0]
        self.c.db.set_progress(src.chat_id,20)
        reader._to_incoming=AsyncMock(side_effect=OSError('fixture'))
        await reader._safe_handle(SimpleNamespace(id=21),src,time.time())
        self.assertIn(src.id,reader.problems)
        await reader._safe_handle(SimpleNamespace(id=22),src,time.time())
        reader._to_incoming.assert_awaited_once()
        self.assertEqual(self.c.db.get_progress(src.chat_id),20)

    async def test_retry_only_failed_sources(self):
        reader=self.c.reader
        reader.state='online'
        self.c.engine.running=True
        self.c.s.sources.append(Source(id='b',title='other',chat_id=-101))
        reader.problems={'a'}
        reader._restore=AsyncMock()
        await reader.retry_pending()
        reader._restore.assert_awaited_once()
        self.assertEqual(reader._restore.await_args.args[0].id,'a')
        self.assertFalse(reader.problems)

    async def test_maintenance_recovers_after_exception(self):
        seen=[]
        recovered=asyncio.Event()
        async def recover():
            seen.append(1)
            if len(seen)==1:
                raise RuntimeError('fixture')
            recovered.set()
        self.c.engine.recover=recover
        task=asyncio.create_task(self.c.maintenance())
        try:
            for _ in range(50):
                if self.c.maintenance_issue:
                    break
                await asyncio.sleep(.01)
            self.assertTrue(self.c.maintenance_issue)
            self.c.notify_wake.set()
            await asyncio.wait_for(recovered.wait(),2)
            await asyncio.sleep(0)
            self.assertFalse(self.c.maintenance_issue)
        finally:
            task.cancel()
            await asyncio.gather(task,return_exceptions=True)

    async def test_terminal_api_error_waits_for_manual_input(self):
        reader=self.c.reader
        reader.api=(12345,'0'*32)
        class ApiIdInvalidError(Exception):
            pass
        reader._session=AsyncMock(side_effect=ApiIdInvalidError())
        task=asyncio.create_task(reader.run())
        try:
            for _ in range(50):
                if reader.state=='api_error':
                    break
                await asyncio.sleep(.01)
            self.assertEqual(reader.state,'api_error')
            await asyncio.sleep(.05)
            reader._session.assert_awaited_once()
        finally:
            task.cancel()
            await asyncio.gather(task,return_exceptions=True)

    async def test_terminal_bot_token_waits_for_manual_input(self):
        bot=self.c.bot
        bot.check=AsyncMock(side_effect=BotApiRejected('Unauthorized'))
        task=asyncio.create_task(bot.run())
        try:
            for _ in range(50):
                if 'токен' in bot.issue:
                    break
                await asyncio.sleep(.01)
            self.assertIn('Обновите токен',bot.issue)
            await asyncio.sleep(.05)
            bot.check.assert_awaited_once()
        finally:
            task.cancel()
            await asyncio.gather(task,return_exceptions=True)

    async def test_bot_reconnects_after_transient_failure(self):
        bot=self.c.bot
        bot.check=AsyncMock(side_effect=[BotApiRejected('Bad Gateway'),'studio_demo_bot'])
        async def block(*args,**kwargs):
            await asyncio.Future()
        bot.call=block
        task=asyncio.create_task(bot.run())
        try:
            for _ in range(50):
                if bot.issue:
                    break
                await asyncio.sleep(.01)
            self.assertTrue(bot.issue)
            bot.wake()
            for _ in range(50):
                if bot.online:
                    break
                await asyncio.sleep(.01)
            self.assertTrue(bot.online)
            self.assertEqual(bot.check.await_count,2)
            self.assertTrue(self.c.notify_wake.is_set())
        finally:
            task.cancel()
            await asyncio.gather(task,return_exceptions=True)

    async def test_bad_pair_does_not_break_service(self):
        self.c.vault.set('pair','[bad')
        self.assertEqual(self.c.new_reader().state,'no_api')

    async def test_second_port_conflict_keeps_desktop_running(self):
        from server import serve, MINI
        from unittest.mock import patch
        import server
        dummy=await asyncio.start_server(lambda r,w:w.close(),'127.0.0.1',0)
        occupied=dummy.sockets[0].getsockname()[1]
        free=await asyncio.start_server(lambda r,w:w.close(),'127.0.0.1',0)
        port=free.sockets[0].getsockname()[1]
        free.close()
        await free.wait_closed()
        import aiohttp
        stop=asyncio.Event()
        with TemporaryDirectory() as home, patch.object(server,'LOCAL',port), patch.object(server,'MINI',occupied):
            task=asyncio.create_task(serve(Path(home),self.key,stop))
            try:
                async with aiohttp.ClientSession() as session:
                    for _ in range(40):
                        await asyncio.sleep(.025)
                        if task.done():
                            await task
                        try:
                            async with session.get('http://127.0.0.1:'+str(port)+'/') as r:
                                self.assertEqual(r.status,200)
                            break
                        except aiohttp.ClientConnectionError:
                            pass
                    else:
                        self.fail('Desktop failed to start')
            finally:
                stop.set()
                await task
                dummy.close()
                await dummy.wait_closed()

    async def test_fresh_setup(self):
        freshdir=TemporaryDirectory()
        fresh=Core(Path(freshdir.name),self.key)
        try:
            fresh.start()
            await asyncio.sleep(.02)
            self.assertFalse(fresh.engine.running)
            self.assertEqual(fresh.state(False)['telegram'],'no_api')
            with self.assertRaises(Problem):
                await fresh.setup(dict(action='pair',id='x',hash='bad'))
        finally:
            await fresh.close()
            freshdir.cleanup()


if __name__=='__main__':
    unittest.main()
