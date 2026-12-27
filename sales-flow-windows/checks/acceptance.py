"""Private, isolated tests. No real bot requests, Telegram login, group or user data."""
import asyncio, json, secrets, sys, time, unittest, tempfile
from pathlib import Path
from unittest.mock import AsyncMock, patch
from types import SimpleNamespace as NS
from datetime import datetime, timezone
import aiohttp, telethon
from telethon import types, errors
from aiohttp.test_utils import TestClient,TestServer,unused_port
ROOT=Path(sys.argv[1]).resolve()
W=ROOT/'sales-flow-windows'
sys.path[:0]=[str(W),str(ROOT/'sales-flow-rc2')]
import server
from server import Core, panel, Source
from control import ticket
from sf.models import Incoming
from test_server import payload
STAGED=(W/'ui/mini/data.mjs').exists()
MODS=W/'ui/mini' if STAGED else Path(sys.argv[2]).resolve()/'dist'
TESTS=Path(__file__).parent
def entry(i,body=None):
    return Incoming('a','Тест A',-100,i,body or f'Ищу графического дизайнера. Нужно разработать логотип для компании модель {i:03}. Бюджет 15 000 рублей. @sample{i:03}',time.time(),time.time())
async def until(check):
    async with asyncio.timeout(4):
        while not check():await asyncio.sleep(.01)
async def localtoken(client,proof):
    r=await client.post('/api/auth',json={'value':proof})
    assert r.status==200,r.status
    return {'Authorization':'Bearer '+(await r.json())['token']}
async def denied(*a,**kw):
    raise AssertionError("Real network transport disabled")
class Local(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.home=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(server.Notifications,'_http',denied))
        self.enterContext(patch.object(telethon,'TelegramClient',side_effect=AssertionError('network disabled')))
        self.key=secrets.token_bytes(32)
        self.bot='12345678:'+secrets.token_urlsafe(27)
        self.c=c=Core(self.home,self.key)
        self.addAsyncCleanup(c.close)
        c.logged_in(NS(id=89,username='sample'))
        c.vault.set('bot',self.bot)
        c.s.bot_chat_id=-50
        c.s.bot_chat_title='Group'
        c.s.sources=[Source(id='a',title='Тест A',chat_id=-100),Source(id='b',title='Тест Б',chat_id=-101)]
        c.cfg.save()
        c.bot.call=AsyncMock(return_value={'message_id':9})
        c.bot.online=True
        self.local=await self.enterAsyncContext(TestClient(TestServer(panel(c)),headers={'Host':'127.0.0.1:'+str(server.LOCAL)}))
        self.mini=await self.enterAsyncContext(TestClient(TestServer(panel(c,True))))
    async def test_native_dual_boot_stop_and_restart(self):
        a,b=unused_port(),unused_port()
        while a==b:b=unused_port()
        root=self.home/'new'
        root.mkdir()
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=2)) as http:
            with patch.object(server,'LOCAL',a),patch.object(server,'MINI',b):
                for i in range(2):
                    stop=asyncio.Event()
                    task=asyncio.create_task(server.serve(root,self.key,stop))
                    try:
                        base='http://127.0.0.1:'
                        for _ in range(80):
                            await asyncio.sleep(.01)
                            if task.done():await task
                            try:
                                r=await http.get(base+str(a)+'/')
                                self.assertEqual(r.status,200);await r.read()
                                break
                            except aiohttp.ClientConnectionError:pass
                        else:self.fail('startup')
                        r=await http.post(base+str(a)+'/api/auth',json={'value':ticket(self.key)})
                        h={'Authorization':'Bearer '+(await r.json())['token']}
                        d=await (await http.get(base+str(a)+'/api/state',headers=h)).json()
                        self.assertEqual((d['running'],d['telegram'],d['miniAvailable']),(False,'no_api',True))
                        for port in (a,b):
                            self.assertEqual((await http.get(base+str(port)+'/api/state')).status,401)
                        self.assertIn('telegram-web-app.js',await (await http.get(base+str(b)+'/')).text())
                    finally:
                        stop.set();await asyncio.wait_for(task,4)
    async def test_real_js_adapter_over_http(self):
        c=self.c
        c.set_running(True)
        for i in range(1,126):self.assertEqual(await c.accept(entry(i)),'notified_only')
        self.assertEqual(await c.accept(entry(126,'Предлагаю свои услуги дизайнера. Делаю логотипы.')),'rejected')
        self.assertEqual(c.bot.call.await_count,125)
        self.assertEqual(await c.accept(entry(125)),'duplicate')
        self.assertTrue(all(call.args[1]['chat_id']==-50 for call in c.bot.call.await_args_list))
        info={'url':str(self.mini.make_url('/')).rstrip('/'),'local':str(self.local.make_url('/')).rstrip('/'),'ticket':ticket(self.key),'auth':payload(self.bot,89),'staged':STAGED}
        # Desktop guard uses the real local port for Node's automatic Host.
        async with TestClient(TestServer(panel(c,False,(port:=unused_port())),port=port)) as local:
            info['local']=str(local.make_url('/')).rstrip('/')
            p=await asyncio.create_subprocess_exec('node',str(TESTS/'adapter.mjs'),str(MODS),stdin=-1,stdout=-1,stderr=-1)
            out,err=await asyncio.wait_for(p.communicate(json.dumps(info).encode()),20)
            self.assertEqual(p.returncode,0,err.decode()[:600])
            print(out.decode().strip())
        self.assertEqual(c.db.db.execute('pragma integrity_check').fetchone()[0],'ok')
    async def test_session_lifetime_and_roles(self):
        auth=payload(self.bot,89)
        mini=await localtoken(self.mini,auth)
        desktop=await localtoken(self.local,ticket(self.key))
        self.assertEqual((await self.mini.post('/api/auth',json={'value':auth})).status,401)
        self.assertEqual((await self.mini.post('/api/auth',json={'value':payload(self.bot,90)})).status,401)
        for t in (self.local,self.mini):
            for path in ('run','source'):
                self.assertEqual((await t.post('/api/'+path,json={})).status,401)
        for path in ('/api/qr','/proof/'+'a'*48):
            self.assertEqual((await self.mini.get(path,headers=mini)).status,404)
        self.assertEqual((await self.mini.post('/api/setup',json={},headers=mini)).status,404)
        self.assertEqual((await self.mini.get('/api/state',headers=desktop)).status,401)
        now=time.time()
        with patch('control.time.time',return_value=now+901):
            self.assertEqual((await self.mini.get('/api/state',headers=mini)).status,401)
            self.assertEqual((await self.local.get('/api/state',headers=desktop)).status,200)
        c=self.c
        c.bot.online=False
        c.set_running(True)
        inc=entry(3);inc.author_user_id=10101;inc.author_access_hash=444444
        await c.accept(inc)
        c.db.update_lead(1,draft='PRIVATE_DRAFT',note='PRIVATE_NOTE')
        if STAGED:
            rr=await self.mini.post('/api/orders',json={},headers=mini)
            self.assertEqual(rr.status,200)
            data=await rr.text()
            for word in ('PRIVATE_DRAFT','PRIVATE_NOTE','user_id','access_hash',self.bot,'bot_chat_id','chat_id','contact_json'):self.assertNotIn(word,data)
            self.assertEqual(rr.headers['Cache-Control'],'no-store')
            self.assertEqual((await self.mini.post('/api/orders',json={},headers=desktop)).status,401)
            self.assertEqual((await self.local.post('/api/orders',json={},headers=desktop)).status,404)
            for bad in ({'before':True},{'before':-2},{'contact':'@Bad'},[]):
                self.assertEqual((await self.mini.post('/api/orders',json=bad,headers=mini)).status,400)
    async def test_persistence_offline_and_backlog(self):
        c=self.c;c.set_running(True);c.bot.online=False
        for i in range(1,52):await c.accept(entry(i))
        self.assertEqual(c.bot.call.await_count,0)
        self.assertEqual(c.db.get_progress(-100),51)
        self.assertEqual(c.state(True)['total'],51)
        self.assertFalse(c.state(True)['last'])

        h=await localtoken(self.mini,payload(self.bot,89))
        await c.close()
        other=Core(self.home,self.key)
        try:
            self.assertTrue(other.engine.running)
            self.assertFalse(other.access.valid(h['Authorization'],True,89))
            self.assertEqual(other.db.get_progress(-100),51)
            other.bot.online=True
            other.bot.call=AsyncMock(return_value={'message_id':7})
            await other.engine.recover()
            sizes=[]
            for _ in range(4):
                await other.engine.flush_notifications()
                sizes.append(other.bot.call.await_count)
            self.assertEqual(sizes,[20,40,51,51])
            self.assertEqual(await other.accept(entry(44)),'duplicate')
            self.assertEqual(other.db.db.execute('pragma integrity_check').fetchone()[0],'ok')
        finally:await other.close()
    async def test_source_persist_failure(self):
        c=self.c
        c.set_running(True)
        h=await localtoken(self.mini,payload(self.bot,89))
        with patch.object(c.cfg,'save',side_effect=OSError('synthetic disk unavailable')):
            r=await self.mini.post('/api/source',json={'id':'a','enabled':False},headers=h)
        self.assertEqual(r.status,503)
        disk=json.loads(c.cfg.path.read_text())['sources'][0]['enabled']
        ram=c.state(True)['sources'][0]['enabled']
        print('Storage write rejected, expected unchanged. In RAM:',ram,'on disk:',disk)
        self.assertEqual(ram,disk,'A failed save changed the live source')
    async def test_all_declared_assets(self):
        for name in ['app.js', 'style.css','icon.svg','favicon.ico']+([x.name for x in MODS.glob('*.mjs')] if STAGED else []):
            r=await self.mini.get('/'+name)
            if STAGED and name=='app.js':
                self.assertEqual(r.status,404,'Only app.mjs should be routed on the v4 Mini App')
                continue
            self.assertEqual(r.status,200,name)
            self.assertEqual(r.headers.get('X-Content-Type-Options'),'nosniff')
            await r.read()
    async def test_synced_production_mode(self):
        h=await localtoken(self.mini,payload(self.bot,89))
        r=await self.mini.post('/api/orders',json={},headers=h)
        print('Mini endpoint orders HTTP',r.status)
        if STAGED:
            self.assertEqual(r.status,200)
            self.assertEqual((await r.json())['items'],[])
        else:self.assertEqual(r.status,404)
    async def test_outage_and_parallel_duplicate(self):
        c=self.c;c.set_running(True)
        c.bot.online=False
        for i in range(1,76):
            a=entry(i);b=entry(i);b.source_id='b';b.chat_id=-101
            result=await asyncio.gather(c.accept(a),c.accept(b))
            self.assertCountEqual(result,['notified_only','duplicate'])
        self.assertEqual(c.state(True)['total'],75)
        self.assertEqual(c.db.get_progress(-101),75)
        self.assertEqual(c.db.get_progress(-100),75)
        c.bot.online=True
        await asyncio.gather(*[c.engine.flush_notifications() for _ in range(6)])
        while c.bot.call.await_count<75:
            n=c.bot.call.await_count
            await c.engine.flush_notifications()
            self.assertGreater(c.bot.call.await_count,n)
        self.assertEqual(c.bot.call.await_count,75)
        self.assertEqual(len({x.args[1]['text'] for x in c.bot.call.await_args_list}),75)
    async def test_first_run_simulated_telegram_then_restart(self):
        # Use the real reader, two-factor flow, bot processing and HTTP routes.
        # Only the MTProto transport and Bot API at the network boundary are fake.
        now=datetime.now(timezone.utc)
        group=types.Chat(id=50,title='Приёмник',photo=types.ChatPhotoEmpty(),participants_count=2,date=now,version=1)
        source=types.Chat(id=100,title='Test source',photo=types.ChatPhotoEmpty(),participants_count=3,date=now,version=1)
        block=types.Chat(id=22,title='Protected',photo=types.ChatPhotoEmpty(),participants_count=1,date=now,version=1,noforwards=True)
        other=types.User(id=91,username='sample_account')
        me=types.User(id=89,username='owner_local')
        holder=NS(authorized=False,history=[],cards=[],groupsent=False)
        scan=asyncio.Event()
        class MockQR:
            url='tg://login?token=synthetic-local'
            async def wait(self,timeout):
                await scan.wait()
                raise errors.SessionPasswordNeededError(request=None)
        class Telegram:
            def __init__(self,*args,**kwargs):pass
            async def connect(self):pass
            async def disconnect(self):pass
            async def is_user_authorized(self):return holder.authorized
            async def qr_login(self):return MockQR()
            async def sign_in(self,password):
                if password!='sample-password':raise errors.PasswordHashInvalidError(request=None)
                holder.authorized=True
            async def get_me(self):return me
            def add_event_handler(self,f,events):holder.handler=f
            async def iter_dialogs(self,**kwargs):
                for entity in [me,other,group,source,block]:yield NS(entity=entity)
            async def get_messages(self,entity,limit):return [NS(id=10)]
            async def iter_messages(self,chat_id,min_id,limit):
                for x in reversed(holder.history):
                    if x.id>min_id:yield x
        async def fake(method,params=None,**kwargs):
            if method=='getMe':return {'username':'owner_mock_bot'}
            if method=='getWebhookInfo':return {'url':''}
            if method=='sendMessage':
                holder.cards.append(params)
                return {'message_id':len(holder.cards)}
            if method=='getUpdates':
                if not holder.groupsent:
                    holder.groupsent=True
                    return [{'update_id':123,'message':{'chat':{'type':'group','id':-50,'title':'Приёмник'},'from':{'id':89},'text':'/start','date':int(time.time())}}]
                await asyncio.Future()
            raise AssertionError(method)
        self.enterContext(patch.object(telethon,'TelegramClient',Telegram))
        d=self.home/'install'
        d.mkdir()
        def message(i):
            return NS(chat=source,message=entry(i).text,post=False,out=False,id=i,date=now,entities=[],sender=other)
        for turn in range(2):
            c=Core(d,self.key);c.bot.call=fake
            c.start()
            try:
                async with TestClient(TestServer(panel(c)),headers={'Host':'127.0.0.1:'+str(server.LOCAL)}) as local:
                    h=await localtoken(local,ticket(self.key))
                    async def setup(action,**data):
                        r=await local.post('/api/setup',json=dict(action=action,**data),headers=h)
                        self.assertEqual(r.status,200,action)
                        return await r.json()
                    if not turn:
                        await setup('pair',id='123',hash='0'*32)
                        await until(lambda:c.reader.qr_url)
                        self.assertIn(b'<svg',await (await local.get('/api/qr',headers=h)).read())
                        scan.set()
                        await until(lambda:c.reader.state=='need_password')
                        await setup('password',password='wrong-sample')
                        await until(lambda:c.state(False)['passwordError'])
                        await setup('password',password='sample-password')
                        await until(lambda:c.reader.state=='online')
                        await setup('bot',token=self.bot)
                        await until(lambda:-50 in c.bot.chats)
                        await setup('group',id=-50)
                        rows=(await setup('list'))['dialogs']
                        self.assertEqual([x['chat_id'] for x in rows],[-100])
                        await setup('add',id=-100)
                        r=await local.post('/api/run',headers=h,json={'running':True})
                        self.assertEqual(r.status,200)
                        await until(lambda:c.reader.live_ready.is_set())
                        await holder.handler(NS(chat_id=-100,message=message(11)))
                        await until(lambda:c.state(True)['last'])
                        self.assertEqual(c.state(True)['total'],1)
                        self.assertEqual(c.db.get_progress(-100),11)
                        holder.history=[message(11),message(12),message(13)]
                    else:
                        await until(lambda:c.reader.state=='online' and c.bot.online)
                        await until(lambda:c.db.get_progress(-100)==13)
                        await c.engine.flush_notifications()
                        await until(lambda:len([x for x in holder.cards if 'Новый заказ' in x['text']])==3)
                        self.assertEqual(c.state(True)['total'],3)
                        self.assertTrue(c.engine.running)
                        self.assertTrue(all(x['chat_id']==-50 for x in holder.cards))
                        self.assertEqual(c.db.get_kv('bot_offset'),'124')
            finally:await c.close()
        for f in d.iterdir():
            if f.is_file():self.assertNotIn(b'sample-password',f.read_bytes())
    async def test_persistence_failure_source_removal_and_pause(self):
        c=self.c;c.set_running(True)
        c.switch(dict(id='b',enabled=False))
        with patch.object(c.cfg,'save',side_effect=OSError('synthetic write failure')):
            with self.assertRaises(OSError):c.switch({'id':'a'},remove=True)
        self.assertTrue(c.engine.running)
        self.assertTrue(c.ready,'Source removed in RAM on failed write')
        self.assertEqual([x.id for x in c.s.sources],['a','b'])
    async def test_group_save_failure(self):
        c=self.c
        c.s.bot_chat_id=0
        c.s.bot_chat_title=''
        c.s.sources=[]
        c.cfg.save()
        c.bot.chats[-50]=dict(id=-50,title='private group')
        with patch.object(c.cfg,'save',side_effect=OSError('test')):
            with self.assertRaises(OSError):await c.setup(dict(action='group',id=-50))
        self.assertFalse(c.s.bot_chat_id,'Group considered active despite failed write')
    async def test_source_add_save_failure(self):
        c=self.c
        c.s.sources=[]
        c.cfg.save()
        c.reader.add_dialog_source=AsyncMock(return_value={'title':'test'})
        with patch.object(c.cfg,'save',side_effect=OSError('test')):
            with self.assertRaises(OSError):await c.setup(dict(action='add',id=-100))
        self.assertFalse(c.s.sources)
    async def test_recover_after_pair_write_error(self):
        freshdir=self.home/'pair'
        freshdir.mkdir()
        c=Core(freshdir,self.key)
        try:
            c.start()
            with patch.object(c.vault,'set',side_effect=OSError('test')):
                with self.assertRaises(OSError):await c.setup(dict(action='pair',id='92',hash='0'*32))
            self.assertFalse(c.reader_job.done(),'Failed API save left no active reader job')
            c.check_workers()
        finally:await c.close()
    async def test_filter_false_positive(self):
        from sf.analyze import analyze
        offer='#помогу #smm #дизайн\nЯ SMM-стратег. В поиске новых проектов. В мои задачи входят продвижение, дизайн для соцсетей и контент-план.'
        order='Ищу дизайнера для упаковки, помогу с исходными материалами.'
        self.assertTrue(analyze(entry(1,order),self.c.s.filters).relevant)
        self.assertFalse(analyze(entry(2,offer),self.c.s.filters).relevant,'Self-promotion mistaken for a lead')
    async def test_separate_lead_time(self):
        c=self.c;c.set_running(True);c.bot.online=False
        await c.accept(entry(104))
        self.assertFalse(c.state(True)['last'])
        self.assertIsNotNone(c.state(True).get('lastLead'),'Missing separate last lead timestamp')
    async def test_limit_and_source_warning(self):
        c=self.c
        c.set_running(True)
        await asyncio.sleep(.01)
        c.reader.state='online'
        c.db.set_progress(-100,5)
        async def hist(*args,**kw):
            for i in range(1010,9,-1):yield NS(id=i,date=datetime.now(timezone.utc),message='',post=True,out=False)
        c.reader.client=NS(iter_messages=hist)
        await c.reader.catch_up({'a'})
        self.assertIn('1000',c.state(True)['sources'][0]['warning'])
        self.assertEqual(c.db.get_progress(-100),1010)
        self.assertEqual(c.db.counts()['found'],0)
    async def test_vault_write_failure(self):
        c=self.c
        with patch('sf.config._atomic_write',side_effect=OSError('synthetic')):
            with self.assertRaises(OSError):c.vault.set('bot','test-new')
        self.assertTrue(c.vault.get('bot')==self.bot,'Uncommitted secret remained active')
    async def test_owner_write_failure(self):
        c=self.c
        with patch.object(c.cfg,'save',side_effect=OSError('synthetic')):
            with self.assertRaises(OSError):c.logged_in(NS(id=89,username='new_name'))
        self.assertEqual(c.s.owner_username,'sample','Uncommitted owner details retained')
    async def test_bot_replacement_session_invalidation(self):
        c=self.c
        mini=await localtoken(self.mini,payload(self.bot,89))
        local=await localtoken(self.local,ticket(self.key))
        c.reader.state='online'
        c.bot_job=c.spawn(asyncio.sleep(1000))
        c.bot.check=AsyncMock(return_value='bot_test')
        c.bot.run=AsyncMock()
        await c.setup(dict(action='bot',token='12345678:'+secrets.token_urlsafe(27)))
        self.assertEqual((await self.mini.get('/api/state',headers=mini)).status,401)
        self.assertEqual((await self.local.get('/api/state',headers=local)).status,200)
if __name__=='__main__':unittest.main(argv=[sys.argv[0],'-v'])
