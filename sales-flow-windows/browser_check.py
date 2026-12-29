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
    assert len(ratios)==3 and ratios[0]>=4.5 and ratios[2]>=4.5,ratios
    # Owner explicitly chose exact #F97316 + white; do not claim WCAG contrast.
    assert 2.75<ratios[1]<2.86,ratios

async def check():
    Path('previews').mkdir(exist_ok=True)
    Reader.run=fake_login
    Notifications.run=fake_poll
    issues=[]
    expected_failure=False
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
                browser=await pw.chromium.launch(executable_path=shutil.which('google-chrome') or shutil.which('chromium'))
                desktop=await browser.new_page(viewport=dict(width=1080,height=780),locale='ru-RU')
                desktop.set_default_timeout(10000)
                desktop.on('pageerror',lambda exc:issues.append(str(exc)))
                desktop.on('response', lambda res: issues.append((res.status,urlsplit(res.url).path)) if res.status >= 400 and not expected_failure else None)
                desktop.on('console',lambda msg: issues.append(msg.text[:130]) if msg.type=='error' and not expected_failure else None)
                desktop.on('dialog',lambda d: (issues.append('Unexpected native browser dialog'),asyncio.create_task(d.dismiss())))
                url='http://127.0.0.1:'+str(LOCAL)+'/#'
                await desktop.goto('about:blank')
                expected_failure=True
                await desktop.route('**/api/auth',lambda r:r.abort(),times=1)
                await desktop.goto(url+ticket(key))
                await desktop.wait_for_selector('[data-act=reconnect]')
                assert '#' not in desktop.url
                expected_failure=False
                await desktop.locator('[data-act=reconnect]').click()
                await desktop.wait_for_selector('input[name=id]')
                await desktop.fill('input[name=id]','701')
                await desktop.locator('#help>summary').click()
                assert '0.1.11' in await desktop.inner_text('#place')
                async with desktop.expect_response('**/api/state'):
                    await desktop.evaluate("window.dispatchEvent(new Event('online'))")
                assert await desktop.input_value('input[name=id]')=='701'
                await desktop.locator('#help>summary').click()
                await desktop.fill('input[name=id]','')
                assert '#' not in desktop.url
                assert await desktop.locator("form").count()==1
                assert await desktop.locator('.current').get_attribute('aria-current')=='step'
                for selector in ('form[data-act=pair] button','.current i'):
                    assert await desktop.locator(selector).evaluate('e=>getComputedStyle(e).color')=='rgb(255, 255, 255)'
                    assert await desktop.locator(selector).evaluate('e=>getComputedStyle(e).backgroundColor')=='rgb(249, 115, 22)'
                await desktop.emulate_media(contrast='more')
                for selector in ('form[data-act=pair] button','.current i'):
                    assert await desktop.locator(selector).evaluate('e=>getComputedStyle(e).color')=='rgb(25, 25, 25)'
                await desktop.emulate_media(contrast='no-preference')
                await desktop.locator('form[data-act=pair] button').hover()
                assert await desktop.locator('form[data-act=pair] button').evaluate('e=>getComputedStyle(e).color')=='rgb(255, 255, 255)'
                assert await desktop.locator('form[data-act=pair] button').evaluate('e=>getComputedStyle(e).backgroundColor')=='rgb(249, 115, 22)'
                await desktop.mouse.move(0,0)
                await desktop.screenshot(path='previews/setup.png',full_page=True)
                await desktop.reload()
                await desktop.wait_for_selector('input[name=id]')
                await desktop.fill('[name=id]','12345')
                await desktop.fill('[name=hash]','0'*31)
                await desktop.click('form[data-act=pair] button')
                await desktop.wait_for_selector('form[data-act=pair] .form-error:not([hidden])')
                assert await desktop.locator('[name=hash]').get_attribute('aria-invalid')=='true'
                assert await desktop.input_value('[name=id]')=='12345'
                assert await desktop.input_value('[name=hash]')=='0'*31
                await desktop.screenshot(path='previews/validation.png',full_page=True)
                await desktop.fill('[name=hash]','0'*32)
                await desktop.click('form[data-act=pair] button')
                await desktop.wait_for_selector('#code')
                qr=desktop.locator('#code[src^="blob:"]')
                await qr.wait_for(state='visible')
                await qr.evaluate('(img) => img.decode()')
                assert await qr.evaluate('(img) => img.naturalWidth')>100
                await desktop.screenshot(path='previews/qr.png',full_page=True)
                await desktop.locator('details[data-name=login-keys] summary').click()
                assert await desktop.locator('form[data-act=pair]').is_visible()
                await desktop.locator('details[data-name=login-keys] summary').click()
                c.reader.qr_url=''
                c.reader.state='need_password'
                c.reader._pw_future=asyncio.get_running_loop().create_future()
                await desktop.wait_for_selector('[name=password]')
                await desktop.screenshot(path='previews/password.png',full_page=True)
                await desktop.click('form[data-act=password] button')
                await desktop.wait_for_selector('form[data-act=password] .form-error:not([hidden])')
                await desktop.fill('[name=password]','offline fixture')
                await desktop.click('form[data-act=password] button')
                assert await asyncio.wait_for(c.reader._pw_future,2)=='offline fixture'
                c.logged_in(SimpleNamespace(id=89,username='studio_demo'))
                c.reader.state='online'
                c.reader.catch_up=AsyncMock()
                c.reader.list_source_dialogs=AsyncMock(return_value=[dict(title='Мир дизайна',chat_id=-1,kind='group'),dict(title='Тест',chat_id=-2,kind='channel')])
                c.reader.add_dialog_source=AsyncMock(return_value=dict(title='Мир дизайна',chat_id=-1))
                await desktop.wait_for_selector('[name=token]')
                await desktop.screenshot(path='previews/bot-setup.png',full_page=True)
                await desktop.fill('[name=token]','invalid')
                await desktop.click('form[data-act=bot] button')
                await desktop.wait_for_selector('form[data-act=bot] .form-error:not([hidden])')
                assert await desktop.locator('[name=token]').get_attribute('aria-invalid')=='true'
                await desktop.fill('[name=token]','12345678:'+secrets.token_urlsafe(27))
                await desktop.click('form[data-act=bot] button')
                await desktop.wait_for_selector('[data-act=group]')
                await desktop.screenshot(path='previews/group-setup.png',full_page=True)
                await desktop.click('[data-act=group]')
                await desktop.wait_for_selector('[data-act=list]')
                await desktop.screenshot(path='previews/source-setup.png',full_page=True)
                await desktop.click('[data-act=list]')
                await desktop.wait_for_selector('#picker:not([hidden])')
                assert not await desktop.locator('#content').is_visible()
                await desktop.fill('#query','not-found')
                assert await desktop.get_by_text('Ничего не найдено. Измените запрос.').is_visible()
                await desktop.fill('#query','МИР')
                assert await desktop.locator('.entry').count()==1
                await desktop.screenshot(path='previews/choose-source.png',full_page=True)
                await desktop.keyboard.press('Escape')
                await desktop.locator('#picker').wait_for(state='hidden')
                await desktop.click('[data-act=list]')
                await desktop.wait_for_selector('#picker:not([hidden])')
                await desktop.click('#close')
                await desktop.locator('#picker').wait_for(state='hidden')
                await desktop.click('[data-act=list]')
                await desktop.fill('#query','МИР')
                c.reader.add_dialog_source.side_effect=ValueError('fixture unavailable')
                expected_failure=True
                await desktop.click('[data-act=add]')
                await desktop.wait_for_selector('#picker-error:not([hidden])')
                assert await desktop.input_value('#query')=='МИР'
                assert await desktop.locator('#picker').is_visible()
                c.reader.add_dialog_source.side_effect=None
                await desktop.click('[data-act=add]')
                await desktop.locator('#picker').wait_for(state='hidden')
                expected_failure=False
                await desktop.wait_for_selector('[data-act=run]')
                await desktop.screenshot(path='previews/ready.png',full_page=True)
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
                # Exact desktop tokens, grid, usable target sizes, small-window layout.
                assert await desktop.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--brand').trim().toLowerCase()")=='#f97316'
                for width in (1366,1080,821,800,600,375,320):
                    await desktop.set_viewport_size(dict(width=width,height=780))
                    assert await desktop.evaluate('document.documentElement.scrollWidth <= innerWidth'),width
                    assert await desktop.locator('.tools button').evaluate_all('els=>els.every(e=>e.getBoundingClientRect().width>=44 && e.getBoundingClientRect().height>=44)'),width
                    if width>=821:
                        boxes=await desktop.locator('.columns > section').evaluate_all('es=>es.map(e=>{let r=e.getBoundingClientRect();return [r.top,r.bottom]})')
                        assert abs(boxes[0][0]-boxes[1][0])<1 and abs(boxes[0][1]-boxes[1][1])<1,boxes
                await desktop.set_viewport_size(dict(width=1080,height=780))
                await desktop.locator('details[data-name=menu] summary').click()
                await desktop.fill('input[name=url]','https://sales.example.org')
                c.s.sources[0].title='Мир дизайна — поиск заказов'
                await desktop.evaluate('refresh()')
                await desktop.get_by_text('Мир дизайна — поиск заказов',exact=True).wait_for()
                assert await desktop.locator('details[data-name=menu]').evaluate('e=>e.open')
                assert await desktop.input_value('input[name=url]')=='https://sales.example.org'
                assert await desktop.locator('input[name=url]').evaluate('e=>document.activeElement===e')
                await desktop.screenshot(path='previews/settings.png',full_page=True)
                await desktop.click('form[data-act=menu] button')
                await desktop.wait_for_selector('#confirm-action:not([hidden])')
                assert not c.db.get_kv('menu_url')
                await desktop.click('#confirm-no')
                await desktop.locator('#confirm-action').wait_for(state='hidden')
                assert not c.db.get_kv('menu_url')
                await desktop.click('form[data-act=menu] button')
                await desktop.wait_for_selector('#confirm-action:not([hidden])')
                await desktop.click('#confirm-yes')
                await desktop.wait_for_selector('[data-act=clearMenu]')
                assert c.db.get_kv('menu_url')=='https://sales.example.org/'
                await desktop.click('[data-act=clearMenu]')
                await desktop.click('#confirm-yes')
                await desktop.wait_for_selector('input[name=url]')
                assert not c.db.get_kv('menu_url')
                await desktop.locator('details[data-name=menu] summary').click()
                await desktop.click('[data-act=remove][data-id=c]')
                await desktop.wait_for_selector('#confirm-action:not([hidden])')
                await desktop.screenshot(path='previews/confirm-remove.png',full_page=True)
                await desktop.keyboard.press('Escape')
                await desktop.locator('#confirm-action').wait_for(state='hidden')
                assert len(c.s.sources)==3
                await desktop.click('[data-act=switch][data-id=b]')
                await desktop.wait_for_selector('[data-act=switch][data-id=b][aria-checked=false]')
                await desktop.click('[data-act=switch][data-id=b]')
                await desktop.wait_for_selector('[data-act=switch][data-id=b][aria-checked=true]')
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
                await mob.route('https://telegram.org/js/telegram-web-app.js',lambda route:route.fulfill(body='window.Telegram={WebApp:{ready(){},expand(){},onEvent(){},initData:'+init+'}};',content_type='application/javascript'))
                await mob.goto('http://127.0.0.1:'+str(MINI)+'/')
                await mob.wait_for_selector('.status [data-act=run]:has-text("Пауза")')
                await mob.wait_for_selector('.overview .recent')
                assert await mob.locator('.overview .metrics .metric').count()==2
                assert await mob.locator('input[name=token]').count()==0
                await mob.screenshot(path='previews/mobile.png',full_page=True)
                await mob.tap('[data-act=run]')
                await mob.wait_for_selector('h2:text("Поиск на паузе")')
                assert not c.engine.running
                await mob.tap('nav [data-id=sources]')
                await mob.wait_for_selector('.switch')
                assert await mob.locator(".switch").count()==3
                await mob.tap('.switch[aria-label="Работа для креаторов"]')
                await mob.wait_for_selector('.switch[aria-label="Работа для креаторов"][aria-checked=false]')
                assert c.s.sources[1].enabled==False
                await mob.tap('nav [data-id=home]')
                await mob.tap('[data-act=run]')
                await mob.wait_for_selector('.status [data-act=run]:has-text("Пауза")')
                assert c.engine.running
                for width in (320,375,430,768):
                    await mob.set_viewport_size(dict(width=width,height=740))
                    assert await mob.evaluate('document.documentElement.scrollWidth <= innerWidth'),width
                # Remove one source only after explicit confirmation; cancel keeps it.
                await desktop.click('[data-act=remove][data-id=c]')
                await desktop.wait_for_selector('#confirm-action:not([hidden])')
                assert len(c.s.sources)==3
                await desktop.click('#confirm-yes')
                await desktop.locator('[data-act=remove][data-id=c]').wait_for(state='detached')
                assert len(c.s.sources)==2
                profile=c.outbox.profile()
                profile.update(mode='draft',sources=[c.s.sources[0].id])
                c.outbox.save(dict(action='save',profile=profile,confirm='allow-draft'))
                c.db.db.execute("INSERT INTO sf_reviews(lead,detail,state,reason,uid,fingerprint,revision,created,due,origin) VALUES(308,'{}','draft','test',0,'demo',1,?,0,'draft')",(time.time(),))
                await desktop.reload()
                await desktop.wait_for_selector('.live')
                await desktop.click('[data-act=run]')
                await desktop.wait_for_selector('#confirm-action:not([hidden])')
                assert 'черновики' in await desktop.inner_text('#confirm-copy')
                await desktop.screenshot(path='previews/pause.png',full_page=True)
                await desktop.click('#confirm-no')
                await desktop.click('[data-act=switch][aria-checked=true]')
                await desktop.wait_for_selector('#confirm-action:not([hidden])')
                await desktop.keyboard.press('Escape')
                assert c.s.running and c.state(False)['drafts']==1
                await desktop.click('[data-act=run]')
                await desktop.click('#confirm-yes')
                await desktop.locator('[data-act=run]:has-text("Запустить")').wait_for()
                assert not c.s.running and not c.state(False)['drafts']
                await browser.close()
        finally:
            for runner in servers:
                await runner.cleanup()
            await c.close()
    print('Browser checks complete.',issues)
    assert not issues
asyncio.run(check())
