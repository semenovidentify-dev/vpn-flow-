"""Exercise two browser contexts against the real HTTP app and a temporary SQLite DB."""
import asyncio
import json
from pathlib import Path
import secrets
import shutil
import sys
import tempfile
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock
from aiohttp.test_utils import TestServer
from playwright.async_api import async_playwright
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import Core, Source, panel
from test_server import payload
from sf.models import Incoming


async def run():
    with tempfile.TemporaryDirectory() as td:
        c=Core(Path(td),secrets.token_bytes(32))
        c.logged_in(SimpleNamespace(id=89,username='sample'))
        token='12345678:'+secrets.token_urlsafe(27)
        c.vault.set('bot',token)
        c.s.bot_chat_id=-50
        c.s.sources=[Source(id='a',title='Вакансии',chat_id=-100),Source(id='b',title='Канал студии',chat_id=-101)]
        c.s.running=c.engine.running=c.bot.online=True
        c.reader.state='online'
        c.bot.call=AsyncMock(return_value={'message_id':7})
        async def submit(n,body,src='a'):
            now=time.time()
            return await c.accept(Incoming(src,'Вакансии' if src=='a' else 'Канал студии',
                                           -100 if src=='a' else -101,n,body,now,now))
        post='Ищу дизайнера. Нужно сделать логотип «Маяк» за 20 000 руб. @sample_01 <страница>'
        assert await submit(1,post)=='notified_only'
        assert await submit(2,post,'b')=='duplicate'
        assert await submit(3,'Погода в субботу будет хорошей.')=='rejected'
        assert await submit(4,'Ищем дизайнера для разработки сайта на Tilda, бюджет 40 000 руб. @sample_02')=='notified_only'
        issues=[]
        Path('previews').mkdir(exist_ok=True)
        try:
            async with TestServer(panel(c,True)) as srv, async_playwright() as pw:
                browser=await pw.chromium.launch(executable_path=shutil.which('google-chrome') or shutil.which('chromium'))
                async def client(width,uid=89):
                    p=await browser.new_page(viewport=dict(width=width,height=820),is_mobile=True,
                                             has_touch=True,locale='ru-RU',reduced_motion='reduce')
                    p.set_default_timeout(6000)
                    p.on('pageerror',lambda e:issues.append(str(e)))
                    p.on('console',lambda msg:issues.append(msg.text[:150]) if msg.type=='error' and 'Failed to load resource' not in msg.text else None)
                    data=json.dumps(payload(token,uid))
                    bridge="""window.Telegram={WebApp:{ready(){},expand(){},onEvent(){},
                      isVersionAtLeast(){return true},contentSafeAreaInset:{top:8,bottom:9},
                      BackButton:{show(){},hide(){},onClick(){}},initData:"""+data+'}};'
                    await p.route('https://telegram.org/js/telegram-web-app.js',
                                  lambda r:r.fulfill(body=bridge,content_type='application/javascript'))
                    await p.goto(str(srv.make_url('/')))
                    if uid==89:
                        await p.wait_for_selector('.overview .tile')
                        assert 'Демо' not in await p.locator('body').inner_text()
                        assert await p.locator('.overview .tile').count()==2
                        assert await p.locator('.metric-num b').all_text_contents()==['2','0']
                    return p
                a,b=await client(390),await client(768)
                bad=await client(320,90)
                await bad.get_by_text('Откройте Sales Flow заново',exact=False).wait_for()
                assert await bad.locator('.tile').count()==0
                await bad.close()
                for w in [320,390,430,768]:
                    await a.set_viewport_size(dict(width=w,height=820))
                    assert await a.evaluate('document.documentElement.scrollWidth <= innerWidth')
                    if w in (390,768):
                        await a.screenshot(path='previews/live-'+str(w)+'.png')
                await a.set_viewport_size(dict(width=390,height=820))
                async def act(p,name):
                    await p.locator('[data-act="'+name+'"]:visible').last.click()
                async def nav(p,name):
                    await p.click('nav [data-id="'+name+'"]')
                async def close(p):
                    await p.click('dialog .grip')
                    await p.locator('dialog').wait_for(state='hidden')
                await act(a,'stats')
                await a.locator('dialog [data-act=duplicates] b:text("1")').wait_for()
                await act(a,'duplicates')
                await a.wait_for_selector('.log-entry')
                await a.click('.log-entry')
                await act(a,'original')
                await a.locator('dialog [data-act=star]').wait_for()
                await close(a)
                await nav(a,'home')
                await a.locator('.tile').last.click()
                await b.locator('.tile').last.click()
                await act(a,'star')
                await a.wait_for_selector('dialog [data-act=star][aria-pressed=true]')
                await a.wait_for_function('document.querySelector("[data-act=star]")?.getAttribute("aria-pressed")==="true"')
                await act(b,'reply')
                await b.locator('dialog [role=status]').wait_for()
                assert not c.db.single(1)['replied']
                await close(b)
                await act(a,'reply')
                await a.wait_for_selector('dialog .response-time')
                await a.locator('.metric-num b:text("1")').first.wait_for()
                await act(a,'yes')
                await a.wait_for_selector('dialog [data-act=yes][aria-pressed=true]')
                await close(a)
                await b.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
                await b.locator('.metric-num b:text("1")').first.wait_for()
                await nav(b,'feed')
                await b.click('[data-act=filter][data-id=star]')
                await b.wait_for_selector('#results .tile')
                assert await b.locator('#results .tile').count()==1
                await b.fill('#search','https://t.me/sample_01')
                await b.wait_for_selector('#results .nickname')
                await b.click('[data-act=filter][data-id=all]')
                await b.fill('#search','Маяк')
                await b.wait_for_selector('#results .tile')
                await b.click('#results .tile')
                await submit(5,'Нужен дизайнер логотипа для кафе Маяк, 35 000 руб. @sample_03')
                await b.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
                await b.wait_for_timeout(300)
                assert await b.locator('dialog[open]').count()==1
                await close(b)
                await b.wait_for_function("document.querySelectorAll('#results .tile').length===2")
                await nav(a,'sources')
                await act(a,'composer')
                await a.fill('#post',post)
                await a.click('#submit')
                await a.locator('dialog [data-act=original]').wait_for()
                await close(a)
                assert c.state(True)['total']==3
                await nav(a,'settings')
                await act(a,'report')
                result=await a.locator('#report').input_value()
                assert 'Оценок — 1' in result and 'sample_' not in result
                await close(a)
                await nav(a,'home')
                await act(a,'period')
                await a.click('[data-act=pick][data-id="3"]')
                await a.locator('.stats-head .picker:text("Всё время")').wait_for()
                assert c.bot.call.await_count==3
                assert not await a.evaluate("JSON.stringify([localStorage,sessionStorage]).includes('sample_')")
                c.access.revoke_mini()
                await b.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
                await b.get_by_text('Откройте Sales Flow заново',exact=False).wait_for()
                assert not await b.locator('.tile,dialog[open],nav').count()
                await browser.close()
        finally:
            await c.close()
        assert not issues,issues
        print('Two v4 clients: owner only, cards, statistics, journal, source preview, conflict, marks, search, deferred sync and revocation OK.')


if __name__=='__main__':
    asyncio.run(run())
