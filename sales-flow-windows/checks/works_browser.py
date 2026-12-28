"""Real Mini App UI and HTTP; all Telegram interactions terminate in an in-memory adapter."""
import asyncio
import json
from pathlib import Path
import secrets
import shutil
import sys
import tempfile
import time
from aiohttp.test_utils import TestServer
from playwright.async_api import async_playwright

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import Core,Source,panel
from test_flow import Sandbox,bind,LINK,POST,OLD,errors
from test_server import payload
from test_works import Media,sample

async def run():
    with tempfile.TemporaryDirectory() as td:
        c=Core(Path(td),secrets.token_bytes(32))
        tg=Media()
        token='12345678:'+secrets.token_urlsafe(27)
        c.logged_in(tg.me)
        c.vault.set('bot',token)
        c.s.bot_chat_id=-50
        c.s.sources=[Source(id='a',title='Тест',chat_id=-100)]
        bind(c,tg)
        c.cfg.save()
        errors_seen=[]
        out=Path('previews')
        out.mkdir(exist_ok=True)
        try:
            async with TestServer(panel(c,True)) as srv, async_playwright() as pw:
                browser=await pw.chromium.launch(executable_path=shutil.which('google-chrome') or shutil.which('chromium'))
                p=await browser.new_page(viewport=dict(width=375,height=810),is_mobile=True,
                    has_touch=True,locale='ru-RU',reduced_motion='reduce')
                p.set_default_timeout(20000)
                p.on('pageerror',lambda e:errors_seen.append(str(e)))
                bridge='window.Telegram={WebApp:{ready(){},expand(){},onEvent(){},initData:'+json.dumps(payload(token,89))+'}};'
                await p.route('https://telegram.org/js/telegram-web-app.js',
                              lambda r:r.fulfill(body=bridge,content_type='application/javascript'))
                await p.goto(str(srv.make_url('/')))
                async def click(action):
                    await p.locator('[data-act="'+action+'"]:visible').first.click()
                async def nav(t):
                    await p.locator('nav [data-id="'+t+'"]').click()
                async def close():
                    await click('close')
                    await p.locator('dialog[open]').wait_for(state='hidden')
                async def shot(name):
                    assert await p.evaluate("document.querySelector('dialog').scrollWidth<=document.querySelector('dialog').clientWidth+1")
                    await p.screenshot(path=str(out/('flow-'+name+'.png')))
                async def act(a):
                    scope='dialog ' if await p.locator('dialog[open]').count() else ''
                    await p.locator(scope+'[data-act="sf-w-'+a+'"]:visible').first.click()
                def field(n):
                    return p.locator('#pf-'+n)
                async def title(t):
                    await p.locator('#modal-heading').get_by_text(t,exact=True).or_(p.locator('#modal-heading',has_text=t)).first.wait_for()
                async def loaded(n):
                    await p.wait_for_function("n=>document.querySelectorAll('#pf-files .pf-row').length===n && !document.querySelector('#pf-upload progress')",arg=n)
                async def pic():
                    await p.wait_for_function("()=>[...document.querySelectorAll('dialog img')].some(i=>i.naturalWidth>0)")
                await nav('settings')
                await act('list')
                await p.get_by_text('Портфолио пока пусто').wait_for()
                await shot('pf-empty')
                await act('new')
                await field('title').fill('Лендинг «Север»')
                await field('category').select_option('web')
                await field('tags').fill('Лендинг, студия, Tilda')
                await field('description').fill('Тестовый проект. <svg onload=invalid>')
                await field('link').fill('https://studio.example/site')
                await shot('pf-new')
                await field('input').set_input_files(dict(name='fake.jpg',mimeType='image/jpeg',buffer=b'bad content'))
                await p.locator('#pf-upload [role=alert]').wait_for()
                await shot('pf-error')
                await act('cancel')
                dropped=[]
                async def disconnect(route):
                    if not dropped and 'at=524288' in route.request.url:
                        dropped.append(True)
                        await route.abort()
                    else:
                        await route.continue_()
                await p.route('**/api/works/part?**',disconnect)
                await field('input').set_input_files([dict(name='project.png',mimeType='image/png',buffer=sample(big=True)),
                    dict(name='case.pdf',mimeType='application/pdf',buffer=sample(fmt='PDF'))])
                await p.locator('[data-act=sf-w-retry]').wait_for()
                await act('retry')
                await p.locator('progress').wait_for()
                await shot('pf-progress')
                await loaded(2)
                assert dropped
                await p.locator('[data-act=sf-w-cover]').last.click()
                await p.locator('[data-act=sf-w-editview]').last.click()
                await pic()
                await act('next')
                await pic()
                await shot('pf-pdf')
                await act('return')
                assert await field('title').input_value()=='Лендинг «Север»'
                await act('save')
                await p.locator('[data-act=sf-w-edit]').wait_for()
                assert await p.locator('.pf-desc svg').count()==0
                assert len(c.works.catalog())==1
                await act('edit')
                await p.locator('[data-act=sf-w-cover]').first.click()
                await field('title').fill('Север · Лендинг')
                await act('save')
                await p.locator('[data-act=sf-w-edit]').wait_for()
                await act('list')
                await act('new')
                await field('title').fill('Студия · Лендинг')
                await field('category').select_option('web')
                await field('tags').fill('лендинг')
                await field('link').fill('https://studio.example/landing')
                await act('save')
                await p.locator('[data-act=sf-w-edit]').wait_for()
                await act('list')
                await pic()
                await shot('pf-grid')
                await field('find').fill('Север')
                assert await p.locator('.pf-tile:visible').count()==1
                await act('open')
                await act('view')
                await pic()
                await act('return')
                await close()
                profile=c.outbox.profile()
                profile.update(mode='draft',sources=['a'])
                c.outbox.save(dict(action='save',profile=profile,confirm='allow-draft'))
                await c.reader._safe_handle(tg.msg(1,OLD),c.s.sources[0],time.time())
                await click('sf-list')
                await p.locator('.pf-picks').wait_for()
                assert await p.locator('.pf-picks .pf-row').count()==2
                await act('pick')
                await p.locator('[data-project]').first.wait_for()
                await shot('pf-picker')
                await act('clear')
                assert not await p.locator('[data-project]').count()
                await p.locator('[data-act=sf-w-toggle]').last.click()
                await p.locator('[data-project]').select_option(index=1)
                await act('inspect')
                await pic()
                await act('return')
                await act('apply')
                await p.locator('[data-act=sf-ask]').wait_for()
                await shot('pf-selected')
                await click('sf-ask')
                assert await p.locator('.pf-picks .pf-row').count()==1
                assert 'PDF' in await p.locator('.pf-picks').inner_text()
                await shot('pf-confirm')
                assert not tg.sent and not tg.files
                await click('sf-approve')
                await p.locator('dialog').get_by_text('В очереди',exact=False).first.wait_for()
                c.outbox.clock=lambda:time.time()+15
                await c.outbox.dispatch()
                assert len(tg.sent)==1 and tg.files[0][0].endswith('.pdf')
                await close()
                await act('list')
                await act('open')
                await act('delete')
                await shot('pf-delete')
                await act('destroy')
                await p.get_by_text('1 проект',exact=True).wait_for()
                assert len(c.works.catalog())==1
                assert not await p.evaluate("JSON.stringify([localStorage,sessionStorage]).includes('Север')")
                assert not errors_seen,errors_seen
                await browser.close()
        finally:
            await c.close()
    print('Owner mobile portfolio: batch, error, retry, cover, PDF paging, edit, matching, replace, confirm, simulated send and delete OK')

if __name__=='__main__':
    asyncio.run(run())
