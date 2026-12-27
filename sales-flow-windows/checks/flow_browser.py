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

async def run():
    with tempfile.TemporaryDirectory() as td:
        c=Core(Path(td),secrets.token_bytes(32))
        tg=Sandbox()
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
                p.set_default_timeout(7000)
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
                await nav('sources')
                await click('sf-dialogs')
                await click('sf-choose')
                await click('sf-join')
                await p.get_by_text('Источник подключён.',exact=False).wait_for()
                assert len(c.s.sources)==2 and not tg.joins
                await close()
                tg.check.request_needed=True
                tg.join_error=errors.InviteRequestSentError(request=None)
                await click('sf-dialogs')
                await click('sf-invite')
                await p.fill('#sf-link',LINK)
                await click('sf-check')
                await p.locator('[data-act=sf-join]').wait_for()
                assert not tg.joins
                await shot('invite')
                await click('sf-join')
                await p.get_by_text('Заявка на вступление отправлена.',exact=False).wait_for()
                assert tg.joins==1
                await close()
                tg.approved()
                await click('sf-dialogs')
                await click('sf-invite')
                await p.fill('#sf-link',LINK)
                await click('sf-check')
                await click('sf-join')
                await p.get_by_text('Источник подключён.',exact=False).wait_for()
                assert len(c.s.sources)==3 and tg.joins==1
                await close()
                await nav('settings')
                await click('sf-filters')
                await p.select_option('#sf-mode','draft')
                await shot('filters')
                await p.fill('#sf-minimum','10000')
                await p.check('input[name=sources][value=a]')
                await click('sf-save')
                await click('sf-arm')
                await p.locator('dialog[open]').wait_for(state='hidden')
                assert c.outbox.profile()['mode']=='draft'
                async def incoming(n,text):
                    await c.reader._safe_handle(tg.msg(n,text),c.s.sources[0],time.time())
                await incoming(1,OLD)
                await click('sf-list')
                await p.locator('[data-act=sf-ask]').wait_for()
                await shot('draft')
                await click('sf-ask')
                assert not tg.sent
                await click('sf-approve')
                await p.locator('dialog').get_by_text('В очереди',exact=False).first.wait_for()
                c.outbox.clock=lambda:time.time()+15
                await c.outbox.dispatch()
                assert len(tg.sent)==1
                await click('sf-events')
                await p.locator('dialog').get_by_text('Telegram подтвердил приём',exact=False).wait_for()
                await close()
                await click('sf-filters')
                await p.select_option('#sf-mode','auto')
                await click('sf-save')
                await p.locator('[data-act=sf-arm]').wait_for()
                assert c.outbox.profile()['mode']=='draft'
                await click('sf-arm')
                await p.locator('dialog[open]').wait_for(state='hidden')
                assert c.outbox.profile()['mode']=='auto'
                await incoming(2,POST.replace('лендинг','логотип'))
                await click('sf-list')
                await p.locator('dialog [data-act=sf-stop]').click()
                await p.locator('dialog').get_by_text('Только поиск',exact=True).wait_for()
                assert c.outbox.profile()['mode']=='search'
                assert not c.state(True)['queued']
                assert not await p.evaluate("JSON.stringify([localStorage,sessionStorage]).includes('NotARealInvite')")
                assert len(tg.sent)==1 and not errors_seen,errors_seen
                await browser.close()
        finally:
            await c.close()
    print('Mobile owner / joined sources / request / approval / settings / confirmed simulated response / log / auto stop OK')

if __name__=='__main__':
    asyncio.run(run())
