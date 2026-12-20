import asyncio,secrets,json
import shutil
from urllib.parse import urlsplit
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import AsyncMock
from playwright.async_api import async_playwright
from test_server import payload
from server import Core,panel,LOCAL,MINI,web,Source
from control import ticket
async def check():
    issues=[]
    with TemporaryDirectory() as tmp:
        key=secrets.token_bytes(32)
        c=Core(Path(tmp),key)
        servers=[]
        try:
            for port in (LOCAL,MINI):
                runner=web.AppRunner(panel(c,port==MINI),access_log=None)
                await runner.setup()
                servers.append(runner)
                await web.TCPSite(runner,'127.0.0.1',port).start()
            async with async_playwright() as pw:
                browser=await pw.chromium.launch(executable_path=shutil.which('google-chrome'))
                desktop=await browser.new_page(viewport=dict(width=1080,height=780),locale='ru-RU')
                desktop.set_default_timeout(5000)
                desktop.on('pageerror',lambda exc:issues.append(str(exc)))
                desktop.on('response', lambda res: issues.append((res.status,urlsplit(res.url).path)) if res.status >= 400 else None)
                desktop.on('console',lambda msg: issues.append(msg.text[:130]) if msg.type=='error' else None)
                url='http://127.0.0.1:'+str(LOCAL)+'/#'
                await desktop.goto('about:blank')
                await desktop.goto(url+ticket(key))
                await desktop.wait_for_selector('input[name=id]')
                assert '#' not in desktop.url
                assert await desktop.locator("form").count()==1
                c.logged_in(SimpleNamespace(id=89,username='sample'))
                c.reader.state='online'
                c.bot.username='Demo_Bot'
                c.bot.online=True
                c.s.bot_chat_title='Тестовые уведомления'
                c.s.bot_chat_id=-50
                c.vault.set('bot',secrets.token_urlsafe(34))
                c.reader.catch_up=AsyncMock()
                c.reader.qr_url='test-only'
                c.reader.qr_rev=1
                c.reader.state='qr_wait'
                await desktop.goto('about:blank')
                await desktop.goto(url+ticket(key))
                qr=desktop.locator('#code[src^="blob:"]')
                await qr.wait_for(state='visible')
                await qr.evaluate('(img) => img.decode()')
                assert await qr.evaluate('(img) => img.naturalWidth')>100
                c.reader.qr_url=''
                c.reader.state='online'
                c.reader.list_source_dialogs=AsyncMock(return_value=[dict(title='Мир креаторов',chat_id=-1,kind='group'),dict(title='Тест',chat_id=-2,kind='channel')])
                c.reader.add_dialog_source=AsyncMock(return_value=dict(title='Мир креаторов',chat_id=-1))
                await desktop.goto('about:blank')
                await desktop.goto(url+ticket(key))
                await desktop.click('[data-act=list]')
                await desktop.fill('#query','МИР')
                assert await desktop.locator('.entry').count()==1
                await desktop.click('[data-act=add]')
                await desktop.click('[data-act=run]')
                await desktop.wait_for_selector('.live')
                assert c.engine.running
                c.s.sources.append(Source(id='b',title='Креатив Фрилансер',chat_id=-3))
                c.s.sources.append(Source(id='c',title='Мари про вакансии — инфобизнес',chat_id=-4))
                await desktop.goto('about:blank')
                await desktop.goto(url+ticket(key))
                await desktop.wait_for_selector('.live')
                assert await desktop.locator(".switch").count()==3
                mob=await browser.new_page(viewport=dict(width=360,height=740),is_mobile=True,has_touch=True,locale='ru-RU')
                mob.on('pageerror',lambda exc:issues.append(str(exc)))
                mob.on('response', lambda res: issues.append((res.status,urlsplit(res.url).path)) if res.status >= 400 else None)
                mob.on('console',lambda msg: issues.append(msg.text[:130]) if msg.type=='error' else None)
                mob.set_default_timeout(5000)
                init=json.dumps(payload(c.vault.get('bot'),89))
                await mob.route('https://telegram.org/js/telegram-web-app.js',lambda route:route.fulfill(body='window.Telegram={WebApp:{ready(){},initData:'+init+'}};',content_type='application/javascript'))
                await mob.goto('http://127.0.0.1:'+str(MINI)+'/')
                await mob.wait_for_selector('.live')
                assert await mob.locator(".switch").count()==3
                assert await mob.locator('input[name=token]').count()==0
                await mob.tap('[data-act=run]')
                await mob.wait_for_selector('h1:text("Поиск на паузе")')
                assert not c.engine.running
                await mob.tap('.switch[data-id=b]')
                await mob.wait_for_selector('[aria-checked=false]')
                assert c.s.sources[1].enabled==False
                await mob.tap('[data-act=run]')
                await mob.wait_for_selector('.live')
                assert c.engine.running
                for width in (320,375,430,768):
                    await mob.set_viewport_size(dict(width=width,height=740))
                    assert await mob.evaluate('document.documentElement.scrollWidth <= innerWidth'),width
                await browser.close()
        finally:
            for runner in servers:
                await runner.cleanup()
            await c.close()
    print('Browser checks complete.',issues)
    assert not issues
asyncio.run(check())
