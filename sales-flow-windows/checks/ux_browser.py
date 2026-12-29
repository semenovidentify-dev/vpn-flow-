"""Responsive and recovery checks against a real temporary server, with Telegram stubbed."""
import asyncio
import json
import os
from pathlib import Path
import secrets
import shutil
import sys
import tempfile
import time

from aiohttp.test_utils import TestServer
from playwright.async_api import async_playwright

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import Core, Source, panel
from test_flow import bind, OLD
from test_works import Media, sample
from test_server import payload

ENGINE=os.getenv('SF_ENGINE','chromium')
SIZES=[(390,844,'light'),(320,568,'dark'),(844,390,'light'),(768,1024,'dark'),(1280,800,'light')]
OUT=Path(os.getenv('SF_CAPTURE','previews'))
OUT.mkdir(parents=True,exist_ok=True)

async def run():
    with tempfile.TemporaryDirectory() as td:
        c=Core(Path(td),secrets.token_bytes(32))
        tg=Media()
        token='12345678:'+secrets.token_urlsafe(27)
        c.logged_in(tg.me)
        c.vault.set('bot',token)
        c.s.bot_chat_id=-50
        c.s.sources=[Source(id='a',title='Проекты для студий',chat_id=-100),
                     Source(id='b',title='Источники'+'Дизайн'*12,chat_id=-101,enabled=False)]
        bind(c,tg)
        c.cfg.save()
        profile=c.outbox.profile()
        profile.update(mode='draft',sources=['a'])
        c.outbox.save(dict(action='save',profile=profile,confirm='allow-draft'))
        await c.reader._safe_handle(tg.msg(1,OLD),c.s.sources[0],time.time())
        assert c.state(True)['drafts']==1 and c.state(True)['queued']==0
        errors=[]
        try:
            async with TestServer(panel(c,True)) as srv, async_playwright() as pw:
                args={'executable_path':shutil.which('google-chrome') or shutil.which('chromium')} if ENGINE=='chromium' else {}
                browser=await getattr(pw,ENGINE).launch(**args)
                print(ENGINE,browser.version,flush=True)
                p=await browser.new_page(viewport=dict(width=390,height=844),is_mobile=ENGINE!='firefox',
                    has_touch=True,locale='ru-RU',reduced_motion='reduce')
                p.set_default_timeout(8500)
                p.on('pageerror',lambda e: errors.append(str(e)))
                original=json.dumps(payload(token,89))
                bridge="""window.Telegram={WebApp:{ready(){},expand(){},onEvent(){},
                    isVersionAtLeast(){return true},contentSafeAreaInset:{top:8,bottom:9},
                    safeAreaInset:{top:9,bottom:13,left:0,right:0},
                    BackButton:{show(){},hide(){},onClick(x){window.testBack=x}},initData:"""+original+'}};'
                await p.route('https://telegram.org/js/telegram-web-app.js',
                              lambda route:route.fulfill(body=bridge,content_type='application/javascript'))
                axe=os.getenv('SF_AXE')
                if axe:
                    await p.add_init_script(path=axe)
                # Connectivity must not be confused with a rejected owner.
                await p.route('**/api/auth',lambda r:r.abort(),times=1)
                await p.goto(str(srv.make_url('/')))
                await p.route('**/api/state',lambda r:r.abort(),times=1)
                async with p.expect_response('**/api/auth') as authenticated:
                    await p.locator('[data-act=reconnect]').click()
                assert (await authenticated.value).status==200
                await p.locator('[data-act=reconnect]').click()
                loc=p.locator
                async def act(key,scope=''):
                    await loc(scope+' [data-act="'+key+'"]:visible').first.click()
                async def nav(key):
                    await loc('nav [data-id="'+key+'"]').click()
                async def close():
                    await loc('dialog .grip').click()
                    await loc('dialog[open]').wait_for(state='hidden')
                findings=[]
                async def check(name,selector):
                    await loc(selector).first.wait_for()
                    await p.evaluate("()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r())))")
                    metrics=await p.evaluate("""()=> {
                        const s=document.querySelector('dialog[open]');
                        const root=s||document.documentElement;
                        const targets=[...root.querySelectorAll('button,select,input:not([hidden]),textarea')].filter(el=>el.offsetWidth);
                        return [document.documentElement.scrollWidth-innerWidth,root.scrollWidth-root.clientWidth,
                          targets.filter(e=>e.getBoundingClientRect().right>innerWidth+2||e.getBoundingClientRect().left< -2)
                          .filter(e=>!e.closest('.seg')).map(e=>[e.id,e.dataset.act]),
                          targets.filter(e=>!e.textContent.trim()&&!e.getAttribute('aria-label')&&!e.labels?.length&&e.type!=='file'&&e.tagName==='BUTTON').map(e=>e.dataset.act)];
                    }""")
                    if width==390 or os.getenv('SF_CAPTURE'):
                        await p.screenshot(path=str(OUT/f'ux-{width}-{name}.png'))
                    if metrics[0]>1 or metrics[1]>1 or metrics[2] or metrics[3]:
                        errors.append((width,name,metrics))
                        print('layout',width,name,metrics,flush=True)
                    if axe and width in (320,390):
                        violations=await p.evaluate("""async()=> {
                            const result=await axe.run(document.querySelector('dialog[open]')||document);
                            return result.violations.map(v=>[v.id,v.impact,v.nodes.map(n=>n.target.join(' ')),v.nodes[0].failureSummary])
                        }""")
                        if violations:findings.append([width,name,violations])
                        (OUT/'axe.json').write_text(json.dumps(findings,ensure_ascii=False))
                    seen.append(name)
                for width,height,tone in SIZES:
                    seen=[]
                    await p.set_viewport_size(dict(width=width,height=height))
                    await p.emulate_media(color_scheme=tone)
                    await nav('home')
                    await check('home','.overview .tile')
                    await act('run','.status')
                    await check('pause','[data-act=accept-pause]')
                    await act('close','dialog .modal-body')
                    await loc('dialog[open]').wait_for(state='hidden')
                    assert c.s.running and c.state(True)['drafts']==1
                    assert await loc('.status-sub [data-act=sf-list]').inner_text()=='Черновики · 1'
                    assert await loc('html').get_attribute('data-tone')==tone
                    await act('sf-list','.status-sub')
                    await check('draft','[data-act=sf-ask]')
                    await act('sf-ask')
                    await check('confirm','[data-act=sf-approve]')
                    await act('sf-list','dialog')
                    await act('sf-all','dialog')
                    await check('all','dialog [data-act=sf-all][aria-pressed=true]')
                    await act('sf-events','dialog')
                    await check('events','dialog [data-act=sf-events][aria-pressed=true]')
                    assert 'Нет разрешения на автоотклик' not in await loc('dialog').inner_text()
                    await act('sf-item','dialog')
                    await loc('dialog .sf-copy').first.wait_for()
                    await close()
                    await act('period')
                    await check('period','dialog .choice')
                    await close()
                    await act('stats')
                    await check('stats','dialog .charts')
                    await close()
                    await nav('feed')
                    await check('feed','#results .tile')
                    await loc('#results .tile').first.click()
                    await check('detail','dialog .detail-by')
                    await close()
                    # A dashboard revision arriving while a search is pending used
                    # to leave only the refresh button in place of the empty result.
                    if width==390:
                        searching,resume=asyncio.Event(),asyncio.Event()
                        async def stalled(route):
                            searching.set()
                            await resume.wait()
                            await route.continue_()
                        await p.route('**/api/orders',stalled,times=1)
                    await p.fill('#search','МоскваНетСовпадений')
                    if width==390:
                        try:
                            await asyncio.wait_for(searching.wait(),5)
                            c.db.set_kv('fixture_revision','search')
                            async with p.expect_response('**/api/dashboard') as response:
                                await p.evaluate("window.dispatchEvent(new Event('online'))")
                            await (await response.value).finished()
                            await p.evaluate("()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r())))")
                        finally:
                            resume.set()
                    await check('empty','#results .empty')
                    await p.fill('#search','')
                    await loc('#results .tile').first.wait_for()
                    await nav('sources')
                    await check('sources','.source-row')
                    await loc('.switch[data-id=a]').click()
                    await check('source-pause','[data-act=accept-pause]')
                    await p.evaluate('window.testBack()')
                    await loc('dialog[open]').wait_for(state='hidden')
                    assert c.s.sources[0].enabled and c.state(True)['drafts']==1
                    if width==390:
                        # Keep a stale snapshot in flight while an owner changes a source.
                        entered,release=asyncio.Event(),asyncio.Event()
                        async def hold(route):
                            result=await route.fetch()
                            entered.set()
                            await release.wait()
                            await route.fulfill(response=result)
                        await p.route('**/api/state',hold,times=1)
                        await p.evaluate("window.dispatchEvent(new Event('online'))")
                        await asyncio.wait_for(entered.wait(),5)
                        toggle='.switch[data-id=b]'
                        try:
                            await loc(toggle).click()
                            await loc(toggle+'[aria-checked=true]').wait_for(timeout=4000)
                            assert c.s.sources[1].enabled
                        finally:
                            async with p.expect_response('**/api/state'):
                                release.set()
                        await loc(toggle+'[aria-checked=true]').wait_for()
                        await loc(toggle).click()
                        await loc(toggle+'[aria-checked=false]').wait_for()
                        assert not c.s.sources[1].enabled
                    await act('composer')
                    await check('composer','#post')
                    await close()
                    await act('sf-dialogs')
                    await check('chats','[data-act=sf-invite]')
                    await act('sf-invite')
                    await check('invite','#sf-link')
                    await close()
                    await nav('settings')
                    await check('settings','.prefs')
                    await act('sf-business')
                    await check('business','#biz-minimum')
                    assert await loc('#biz-minimum').input_value()=='9000'
                    await p.select_option('#biz-category','web')
                    await p.fill('#biz-minimum','24000')
                    await p.fill('#biz-days','Уточнить по объёму')
                    await p.fill('#biz-offer','Предлагаю начать со структуры страницы.')
                    await loc('#biz-about summary').click()
                    await p.fill('#biz-contact','@profile_test')
                    await check('about-owner','#biz-contact')
                    await p.evaluate('window.testBack()')
                    await loc('#biz-guard:not([hidden])').wait_for()
                    await act('sf-keep')
                    await act('sf-business-save')
                    await loc('.biz-ok').wait_for()
                    assert await loc('#biz-minimum').input_value()=='24000'
                    await close()
                    await act('sf-business')
                    await p.select_option('#biz-category','web')
                    assert await loc('#biz-contact').input_value()=='@profile_test'
                    assert await loc('#biz-minimum').input_value()=='24000'
                    await close()
                    await act('sf-list','#view')
                    await act('sf-write','dialog')
                    await check('writer','#biz-body')
                    assert not await loc('[data-act=sf-insert][data-id=terms]').count()
                    await p.fill('#biz-body','Здравствуйте! Можно посмотреть страницу?')
                    await loc('[data-act=sf-insert][data-id=offer]').click()
                    await loc('#biz-final').scroll_into_view_if_needed()
                    await check('client-preview','#biz-final')
                    outgoing=await loc('#biz-final').inner_text()
                    assert 'структуры страницы' in outgoing and '24' not in outgoing
                    await act('sf-write-save')
                    await loc('dialog [data-act=sf-clip]').first.wait_for()
                    assert await loc('dialog .sf-copy').inner_text()==outgoing
                    await act('sf-clip','dialog')
                    await loc('dialog [data-copied]:not(:empty)').wait_for()
                    await act('sf-ask')
                    assert await loc('dialog .sf-copy').inner_text()==outgoing
                    await close()
                    await act('info')
                    await check('about','dialog[data-kind=info][open]')
                    await close()
                    await act('report')
                    await check('report','#report')
                    await close()
                    await act('sf-filters')
                    await check('rules','#sf-mode')
                    await loc('#sf-day').scroll_into_view_if_needed()
                    await check('limits','#sf-hour')
                    if width==390:
                        await loc('#sf-mode').select_option('search')
                        assert not await loc('#sf-delivery').is_visible()
                        await p.evaluate('window.testBack()')
                        await loc('#sf-rule-guard').wait_for()
                        await act('sf-continue-rules')
                        await act('sf-save')
                        await loc('[data-act=sf-arm]').wait_for()
                        await p.evaluate('window.testBack()')
                        assert await loc('#sf-mode').input_value()=='search'
                        await loc('#sf-mode').select_option('draft')
                        assert await loc('[name=sources][value=a]').is_checked()
                        await act('sf-save')
                        await loc('dialog[open]').wait_for(state='hidden')
                        assert c.state(True)['drafts']==1
                    else:
                        await close()
                    await act('journal','#view')
                    await check('journal','.log-entry')
                    await nav('settings')
                    await act('sf-w-list')
                    await check('catalog','.pf-empty')
                    await act('sf-w-new')
                    await check('new','#pf-title')
                    await p.fill('#pf-title','Обложка тестового проекта')
                    await p.select_option('#pf-category','web')
                    await p.evaluate('window.testBack()')
                    await check('guard','#pf-warning:not([hidden])')
                    await act('sf-w-stay')
                    assert await loc('#pf-title').input_value()=='Обложка тестового проекта'
                    await p.evaluate('history.back()')
                    await loc('#pf-warning:not([hidden])').wait_for()
                    await act('sf-w-leave')
                    await loc('.pf-empty').wait_for()
                    await close()
                    print(width,height,tone,len(seen),'screens',flush=True)
                await p.set_viewport_size(dict(width=390,height=844))
                entered,release=asyncio.Event(),asyncio.Event()
                async def slow(route):
                    entered.set()
                    await release.wait()
                    await route.continue_()
                await p.route('**/api/outbox',slow,times=1)
                await act('sf-list','#view')
                await asyncio.wait_for(entered.wait(),5)
                await close()
                await p.wait_for_timeout(40)
                release.set()
                await p.wait_for_timeout(180)
                assert not await loc('dialog[open]').count()
                await act('sf-w-list')
                await act('sf-w-new')
                await p.fill('#pf-title','Подборка работ')
                await p.select_option('#pf-category','web')
                shots=[]
                def count(r):
                    if r.url.endswith('/api/works') and r.post_data_json.get('action')=='image':
                        shots.append(r.post_data_json['id'])
                p.on('request',count)
                files=[dict(name=x+'.png',mimeType='image/png',buffer=sample(x)) for x in ('blue','red','blue','navy')]
                await loc('#pf-input').set_input_files(files)
                await loc('#pf-upload [role=alert]').wait_for(timeout=35000)
                assert await loc('#pf-files .pf-row').count()==3
                assert 'уже добавлен' in await loc('#pf-upload').inner_text()
                await act('sf-w-cancel')
                await p.wait_for_function("()=>document.querySelectorAll('#pf-files .pf-ready').length===3")
                for i in [1,0,2]:
                    await loc('[data-act=sf-w-cover]').nth(i).click()
                    await p.wait_for_function("()=>document.querySelectorAll('#pf-files .pf-ready').length===3")
                assert len(shots)==3,shots
                await loc('[data-act=sf-w-editview]').first.click()
                await loc('.pf-zoom .pf-ready').wait_for()
                await p.evaluate('window.testBack()')
                await loc('#pf-title').wait_for()
                assert await loc('#pf-files .pf-row').count()==3
                # Lose the HTTP acknowledgement after a real commit. The whole
                # alert has to be visible above the action bar, and retry is safe.
                lost=[]
                async def disconnect(route):
                    if route.request.post_data_json['action']=='save' and not lost:
                        reply=await route.fetch()
                        assert reply.status==200
                        lost.append(True)
                        await route.abort()
                    else:
                        await route.continue_()
                await p.route('**/api/works',disconnect)
                await act('sf-w-save')
                await loc('#sf-error:not(:empty)').wait_for()
                assert lost and len(c.works.catalog())==1
                await p.wait_for_timeout(200)
                rects=await p.evaluate('''()=>{
                    const r=document.querySelector('#sf-error').getBoundingClientRect();
                    const bounds=document.querySelector('.pf-actions').getBoundingClientRect();
                    return [r.top,r.bottom,bounds.top,bounds.bottom,document.querySelector('.modal-head').getBoundingClientRect().bottom,innerHeight];
                }''')
                a,b,c1,d1,head,h=rects
                assert a>=head-1 and b<=c1+1 and d1<=h+1,rects
                await act('sf-w-save')
                await loc('[data-act=sf-w-edit]').wait_for()
                assert len(c.works.catalog())==1
                await act('sf-w-list','dialog')
                await p.fill('#pf-find','подборка')
                await act('sf-w-open')
                await act('sf-w-list','dialog')
                assert await loc('#pf-find').input_value()=='подборка'
                await act('sf-w-new')
                await p.fill('#pf-title','Скрыть при потере доступа')
                c.access.revoke_mini()
                await p.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
                await p.get_by_text('Откройте Sales Flow заново',exact=False).wait_for()
                assert not await loc('#pf-form').count()
                assert not tg.sent and not tg.joins
                await p.route('https://telegram.org/js/telegram-web-app.js',
                    lambda route:route.fulfill(body=bridge.replace(original,json.dumps(payload(token,89))),content_type='application/javascript'))
                await p.reload()
                await act('run','.status')
                await act('accept-pause','dialog')
                await loc('.status [data-act=run]:has-text("Запустить")').wait_for()
                assert not c.s.running and not c.state(True)['drafts'] and not tg.sent
                await browser.close()
        finally:
            await c.close()
    assert not errors,errors[:8]
    print('Responsive screens, back navigation, duplicate batch, thumbnail requests, search and logout OK')

if __name__=='__main__':
    asyncio.run(run())
