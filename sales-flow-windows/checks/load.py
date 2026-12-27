"""Small repeatable offline workload. Run on a staged copy, never against a user's DB."""
import asyncio, json, statistics, sys, tempfile, time, secrets
from pathlib import Path
from unittest.mock import AsyncMock
from aiohttp.test_utils import TestClient,TestServer
root=Path(sys.argv[1]).resolve()
sys.path.insert(0,str(root/'sales-flow-windows'))
from server import Core, Source, panel
from test_server import payload
from sf.models import Incoming
async def run():
    with tempfile.TemporaryDirectory() as d:
        c=Core(Path(d),secrets.token_bytes(32))
        try:
            token='12345678:'+secrets.token_urlsafe(27)
            c.vault.set('bot',token)
            c.s.owner_user_id=89
            c.s.bot_chat_id=-50
            c.s.sources=[Source(id='a',title='Тест',chat_id=-100)]
            c.bot.call=AsyncMock(side_effect=AssertionError('No external transport'))
            c.bot.online=False
            c.set_running(True)
            start=time.perf_counter()
            for i in range(1,1001):
                now=time.time()
                m=Incoming('a','Тест',-100,i,f'Нужен дизайнер для разработки логотипа проекта Маяк {i}. 20 000 руб. @sample{i:04}',now,now)
                assert await c.accept(m)=='notified_only'
                assert await c.accept(m)=='duplicate'
            print('1000 unique + 1000 duplicate inputs: %.2f sec'%(time.perf_counter()-start))
            assert c.db.get_progress(-100)==1000 and c.state(True)['total']==1000
            c.bot.call.assert_not_called()
            db=c.db.db
            db.execute('BEGIN')
            sql="""INSERT INTO leads(dedupe_key,chat_id,msg_id,source_title,text,contact_json,services,status,created_at)
                   VALUES(?,-101,?,'Тест',?,?,'["logo"]','notified',?)"""
            db.executemany(sql,((f'test-{i}',i,'Пример задания для дизайн-студии. '*15,json.dumps({'username':f'test{i}'}),now) for i in range(49000)))
            db.execute('COMMIT')
            assert c.state(True)['total']==50000
            async with TestClient(TestServer(panel(c,True))) as client:
                t=await client.post('/api/auth',json={'value':payload(token,89)})
                headers={'Authorization':'Bearer '+(await t.json())['token']}
                for kind in ['state','orders','missing_contact']:
                    ts=[]
                    for _ in range(12):
                        start=time.perf_counter()
                        if kind=='state':
                            r=await client.get('/api/state',headers=headers)
                        else:
                            r=await client.post('/api/orders',headers=headers,json={'contact':'missing_contact' if kind=='missing_contact' else ''})
                        assert r.status==200, r.status
                        v=await r.json()
                        if kind=='state':assert v['total']==50000
                        if kind=='orders':assert len(v['items'])==60
                        if kind=='missing_contact':assert not v['items']
                        ts.append((time.perf_counter()-start)*1000)
                    print('50k rows, 12 sequential HTTP requests,',kind,'median %.1f ms, max %.1f ms'%(statistics.median(ts),max(ts)))
            print('SQLite integrity:',db.execute('pragma integrity_check').fetchone()[0])
        finally:await c.close()
asyncio.run(run())
