import asyncio,secrets,json,time
import shutil
from urllib.parse import urlsplit
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import AsyncMock
from playwright.async_api import async_playwright
from test_server import payload
from server import Core,panel,LOCAL,MINI,web,Source,Reader,Notifications
from control import ticket
# All accounts, chats and updates in this process are synthetic.
async def fake_login(r):
    if not r.api:
        await asyncio.Future()
    await r._login_wanted.wait()
    r.qr_url='test-only'
    r.qr_rev=1
    r.state='qr_wait'
    await asyncio.Future()

async def fake_poll(bot):
    if bot.get_token():
        bot.online=True
        await bot.process({'chat':{'id':-50,'type':'group','title':'Заявки студии'},
                           'from':{'id':89},'text':'/start','date':time.time()})
    await asyncio.Future()

async def check_contrast(page):
    # Buttons have opaque foregrounds and backgrounds.
    ratios=await page.locator('.hero button,.sources button.soft,.destination button').evaluate_all("""
    elements=>elements.map(el=>{
        const luminance = rgb => {
            const linear = rgb.match(/[0-9]+/g).slice(0,3).map(n=>n/255)
               .map(n=>n<=0.04045?n/12.92:((n+0.055)/1.055)**2.4);
            return 0.2126*linear[0]+0.7152*linear[1]+0.0722*linear[2];
        };
        const css = getComputedStyle(el);
        const a=luminance(css.color), b=luminance(css.backgroundColor);
        return (Math.max(a,b)+0.05)/(Math.min(a,b)+0.05);
    })""")
    assert len(ratios)==3 and min(ratios)>=4.5,ratios

async def check():
    Path('previews').mkdir(exist_ok=True)
    Reader.run=fake_login
    Notifications.run=fake_poll
    issues=[]
    with TemporaryDirectory() as tmp:
        key=secrets.token_bytes(32)
        c=Core(Path(tmp),key)
        c.bot.call=AsyncMock(return_value={'message_id':7})
        c.bot.check=AsyncMock(return_value='studio_demo_bot')
        c.start()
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
                desktop.set_default_timeout(10000)
                desktop.on('pageerror',lambda exc:issues.append(str(exc)))
                desktop.on('response', lambda res: issues.append((res.status,urlsplit(res.url).path)) if res.status >= 400 else None)
                desktop.on('console',lambda msg: issues.append(msg.text[:130]) if msg.type=='error' else None)
                url='http://127.0.0.1:'+str(LOCAL)+'/#'
                await desktop.goto('about:blank')
                await desktop.goto(url+ticket(key))
                await desktop.wait_for_selector('input[name=id]')
                assert '#' not in desktop.url
                assert await desktop.locator("form").count()==1
                await desktop.screenshot(path='previews/setup.png',full_page=True)
                await desktop.reload()
                await desktop.wait_for_selector('input[name=id]')
                await desktop.fill('[name=id]','12345')
                await desktop.fill('[name=hash]','0'*31)
                await desktop.click('form[data-act=pair] button')
                await desktop.wait_for_selector('#notice')
                assert await desktop.input_value('[name=id]')=='12345'
                assert await desktop.input_value('[name=hash]')=='0'*31
                await desktop.fill('[name=hash]','0'*32)
                await desktop.click('form[data-act=pair] button')
                await desktop.wait_for_selector('#code')
                qr=desktop.locator('#code[src^="blob:"]')
                await qr.wait_for(state='visible')
                await qr.evaluate('(img) => img.decode()')
                assert await qr.evaluate('(img) => img.naturalWidth')>100
                c.reader.qr_url=''
                c.reader.state='need_password'
                c.reader._pw_future=asyncio.get_running_loop().create_future()
                await desktop.fill('[name=password]','offline fixture')
                await desktop.click('form[data-act=password] button')
                assert await asyncio.wait_for(c.reader._pw_future,2)=='offline fixture'
                c.logged_in(SimpleNamespace(id=89,username='studio_demo'))
                c.reader.state='online'
                c.reader.catch_up=AsyncMock()
                c.reader.list_source_dialogs=AsyncMock(return_value=[dict(title='Мир дизайна',chat_id=-1,kind='group'),dict(title='Тест',chat_id=-2,kind='channel')])
                c.reader.add_dialog_source=AsyncMock(return_value=dict(title='Мир дизайна',chat_id=-1))
                await desktop.fill('[name=token]','12345678:'+secrets.token_urlsafe(27))
                await desktop.click('form[data-act=bot] button')
                await desktop.click('[data-act=group]')
                await desktop.click('[data-act=list]')
                await desktop.fill('#query','МИР')
                assert await desktop.locator('.entry').count()==1
                await desktop.click('[data-act=add]')
                await desktop.click('[data-act=test]')
                await desktop.wait_for_selector('#notice.good')
                assert c.bot.call.await_args.args[1]['chat_id']==-50
                await desktop.click('[data-act=run]')
                await desktop.wait_for_selector('.live')
                assert c.engine.running
                c.s.sources.append(Source(id='b',title='Работа для креаторов',chat_id=-3))
                c.s.sources.append(Source(id='c',title='Дизайн и брендинг',chat_id=-4))
                await desktop.goto('about:blank')
                await desktop.goto(url+ticket(key))
                await desktop.wait_for_selector('.live')
                assert await desktop.locator(".switch").count()==3
                await check_contrast(desktop)
                await desktop.screenshot(path='previews/dashboard.png',full_page=True)
                await desktop.emulate_media(color_scheme='dark')
                await desktop.wait_for_timeout(250)
                await check_contrast(desktop)
                await desktop.screenshot(path='previews/dark.png',full_page=True)
                mob=await browser.new_page(viewport=dict(width=360,height=740),is_mobile=True,has_touch=True,locale='ru-RU')
                mob.on('pageerror',lambda exc:issues.append(str(exc)))
                mob.on('response', lambda res: issues.append((res.status,urlsplit(res.url).path)) if res.status >= 400 else None)
                mob.on('console',lambda msg: issues.append(msg.text[:130]) if msg.type=='error' else None)
                mob.set_default_timeout(10000)
                init=json.dumps(payload(c.vault.get('bot'),89))
                await mob.route('https://telegram.org/js/telegram-web-app.js',lambda route:route.fulfill(body='window.Telegram={WebApp:{ready(){},initData:'+init+'}};',content_type='application/javascript'))
                await mob.goto('http://127.0.0.1:'+str(MINI)+'/')
                await mob.wait_for_selector('.live')
                assert await mob.locator(".switch").count()==3
                assert await mob.locator('input[name=token]').count()==0
                await mob.screenshot(path='previews/mobile.png',full_page=True)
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
