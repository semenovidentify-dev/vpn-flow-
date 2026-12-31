#!/usr/bin/env python3
"""Real Chromium at phone and desktop widths using the actual Manager HTTP handler.
Synthetic credentials and mocked service acknowledgements only; no live VPN.
"""
import json, os, tempfile, threading, time
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch
from playwright.sync_api import sync_playwright, expect
import manager as m
from test_awg_manager import Fake,PROFILE,NEW_PRIV,key
import awg_manager as awg
from urllib.request import Request,urlopen
from urllib.parse import urlencode
import base64

def bundle(key):
    return 'olcrtc-bundle://v1?mts=https%3A%2F%2Fmy.mts-link.ru%2Fj%2F123%2F456&ktalk=https%3A%2F%2Ffixture.ktalk.ru%2Ftest-room&key='+key+'&name=LTE-Permanent'

def assert_stale_bulk():
    try:m.legacy_lte_bulk('0'*32)
    except m.paired_access.PairError:return
    raise AssertionError('stale preview accepted')

def main(scenario=None):
    with tempfile.TemporaryDirectory() as d:
        state=Path(d); room=state/'ktalk.room'
        room.write_text('https://fixture.ktalk.ru/test-room'); room.chmod(0o600)
        owner={'id':'1'*32,'name':'Владелец','key':'a'*64,'owner':True,'active':True}
        guest={'id':'2'*32,'name':'Тестовый пользователь','key':'b'*64,'owner':False,'active':True}
        ident={'pid':'123','invocation':'a'*32}
        kid=m.key_id(guest['key'])
        stats={'link':'up','keys':{kid:{'up':18100000000,'down':50000000000}},'total':{'up':18100000000,'down':50000000000}}
        kstats={'link':'up','keys':{kid:{'up':29100000,'down':100000000}},'total':{'up':29100000,'down':100000000},'sessions':{kid:1}}
        reserve={'configured':True,'running':True,'stats':kstats,'sync':None}
        out=Path('browser-evidence'); out.mkdir(exist_ok=True)
        applied={owner['key'],guest['key']}
        def ack(*args):
            nonlocal applied
            keys={u['key'] for u in m.load()['users'] if u['active']}
            count=len(keys); added=len(keys-applied); removed=len(applied-keys)
            applied=keys
            return [{'_PID':'123','_SYSTEMD_INVOCATION_ID':'a'*32,'MESSAGE':f'key ring reloaded: {count} keys (added {added}, removed {removed}), closed {removed} peers'}]
        with patch.object(m,'STATE',state),patch.object(m,'RING',state/'keys.txt'),patch.object(m,'KTALK_ROOM',room),patch.object(m,'ready',return_value=True),patch.object(m,'identity',return_value=ident),patch.object(m,'checkpoint',return_value={**ident,'cursor':'test'}),patch.object(m,'active',return_value=True),patch.object(m,'cmd',return_value=type('R',(),{'returncode':0})()) as mocked_cmd,patch.object(m,'journal_entries',side_effect=ack),patch.object(m,'diagnostic',return_value={'vpn_active':True,'old_manager_active':False}),patch.object(m,'read_stats',return_value=stats),patch.object(m,'reserve_snapshot',return_value=reserve),patch.object(m,'installed_revision',return_value=''):
            m.save({'prefix':'olcrtc://mtslink?vp8channel@https://my.mts-link.ru/j/123/456#','suffix':'','users':[owner,guest]})
            m.atomic(state/'apply.json',json.dumps({'status':'confirmed','digest':m.ring_digest(),'identity':ident,'result':{'count':2,'closed':0}}))
            now=int(time.time())
            today=m.utc_day(now); previous=today-timedelta(days=1)
            for provider,amount,prior in (('mtslink',3100000000,50200000000),('ktalk',126000000,0)):
                with m.history_db(provider) as db:
                    for date,value in ((today,amount),(previous,prior)):
                        day=date.isoformat()
                        db.execute('INSERT INTO daily VALUES(?,?,?,?)',(day,kid,value,0))
                        db.execute('INSERT INTO coverage VALUES(?,?,?)',(day,1,0))
                    db.execute('INSERT INTO baseline VALUES(1,?,?,?)',(now,'a'*32,'{}'))
                    db.execute('INSERT INTO recent_activity VALUES(?,?)',(kid if provider=='mtslink' else m.key_id(owner['key']),now))
                    if provider=='ktalk': db.execute('INSERT INTO recent_activity VALUES(?,?)',(kid,now))
            cfg=state/'ddns.json';cfg.write_text('{"provider":"duckdns","subdomain":"example-flow"}');m.FLOW_CORE_CONFIG=cfg
            m.atomic(state/'vps-billing.json',json.dumps({'service':'123456','due':(today+timedelta(days=9)).isoformat(),'amount':'560'}))
            m.publish_snapshot(stats,{},reserve=reserve)
            srv=m.ThreadingHTTPServer(('127.0.0.1',8790),m.Handler); srv.password='fixture'; srv.csrf='test'
            threading.Thread(target=srv.serve_forever,daemon=True).start()
            try:
                with patch.object(m,'flow_core_health',return_value={'ip':'8.8.4.4','dns':'Совпадает','sync':'Активна','vpn':'Службы запущены'}) as health,sync_playwright() as p:
                    browser=p.chromium.launch(headless=True,executable_path=os.environ.get('CHROMIUM_PATH') or None,args=['--no-sandbox','--disable-dev-shm-usage','--disable-gpu'])
                    fake=Fake(); original=awg.Manager; awgobj=original(state,fake)
                    with patch.object(m.awg_manager,'Manager',return_value=awgobj):
                        if scenario:
                            with browser.new_context(viewport={'width':390,'height':844},http_credentials={'username':'admin','password':srv.password},permissions=['clipboard-read','clipboard-write']) as context:
                                page=context.new_page();errors=[]
                                page.on('pageerror',lambda error:errors.append(str(error)))
                                scenario(page,context,locals())
                            browser.close()
                            return
                        for width,height in [(320,700),(390,844),(1280,900)]:
                            context=browser.new_context(viewport={'width':width,'height':height},http_credentials={'username':'admin','password':'fixture'})
                            page=context.new_page(); errors=[]; seen=[]
                            page.on('pageerror',lambda error:errors.append(str(error)))
                            page.on('request',lambda req:seen.append(req.url))
                            page.goto('http://127.0.0.1:8790/#home')
                            expect(page.locator('#flow-core-ip')).to_have_text('8.8.4.4')
                            assert not any('view=awg-status' in u for u in seen)
                            dock=page.locator('nav.manager-nav a')
                            assert dock.count()==5
                            for slot in dock.all(): assert slot.bounding_box()['width']>=44
                            if width==320:
                                page.route('**/?view=paired-status',lambda route:route.abort('failed'))
                                page.locator('nav a[href="#access"]').click()
                                expect(page.locator('#pair-retry-list')).to_be_visible()
                                page.screenshot(path=str(out/'load-error-320.png'),full_page=False)
                                page.unroute('**/?view=paired-status')
                                page.locator('#pair-retry-list').click()
                            else:page.locator('nav a[href="#access"]').click()
                            expect(page.locator('#pair-open')).to_be_visible()
                            expect(page.locator('#pair-list')).not_to_be_empty();expect(page.locator('#pair-feedback')).to_have_text("");assert page.locator('#pair-old-lte .legacy-access').count()==1;expect(page.locator('#pair-old-lte .legacy-access')).to_be_hidden()
                            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'),width
                            assert NEW_PRIV not in page.content()
                            if width==320:
                                # Preflight refuses incomplete initial setup without changing LTE or Wi-Fi.
                                page.locator('#pair-open').click();page.locator('#pair-form input[name=name]').fill('Мой Pixel')
                                page.locator('#pair-form input[name=owner]').check();expect(page.locator('#pair-form input[value=lte]')).to_be_disabled();expect(page.locator('#pair-form input[value=wifi]')).to_be_disabled();page.screenshot(path=str(out/'owner-form-320.png'),full_page=False);page.route('**/?view=awg-status',lambda route:route.abort('failed'));page.locator('#pair-form button[type=submit]').click()
                                expect(page.locator('#awg-template-retry')).to_be_visible()
                                expect(page.locator('#awg-template-status')).to_contain_text('Сервер не ответил')
                                expect(page.locator('#awg-configure')).to_be_disabled()
                                page.screenshot(path=str(out/'inline-server-error-320.png'),full_page=False)
                                page.unroute('**/?view=awg-status');page.locator('#awg-template-retry').click()
                                expect(page.locator('#awg-template-retry')).to_be_hidden()
                                expect(page.locator('#awg-configure')).to_be_enabled()
                                expect(page.locator('#pair-template-host')).to_be_visible();expect(page.locator('#awg-template')).to_be_visible();expect(page.locator('#pair-form input[name=name]')).to_have_value('Мой Pixel')
                                assert len(m.load()['users'])==2 and not fake.writes
                                submit=page.locator('#awg-template-form button[type=submit]')
                                expect(submit).to_be_disabled();expect(submit).to_have_text('Проверить и сохранить')
                                blank=page.evaluate("async ()=>{let r=await fetch('/',{method:'POST',headers:{Accept:'application/json','Content-Type':'application/x-www-form-urlencoded'},body:new URLSearchParams({csrf:'test',action:'awg_template',config:''})});return [r.status,(await r.json()).error]}")
                                assert blank[0]==400 and 'файл .conf' in blank[1],blank
                                page.locator('#awg-template details summary').click();page.locator('#awg-template-text').fill('bad profile')
                                submit.click();expect(page.locator('#awg-feedback')).not_to_be_empty()
                                expect(submit).to_have_text('Проверить и сохранить');expect(submit).to_be_enabled()
                                assert 'Создание' not in page.locator('#awg-feedback').inner_text() and not fake.writes
                                assert page.locator('#awg-template-form input[type=hidden]').count()==0
                                # Real browser file read: delay, force File.text failure and verify FileReader fallback.
                                page.evaluate("()=>{window.__fileText=File.prototype.text;File.prototype.text=function(){return new Promise((_,reject)=>setTimeout(()=>reject(Error('mock file provider')),350))}}")
                                page.locator('#awg-template-file').set_input_files({'name':'test.conf','mimeType':'text/plain','buffer':('\ufeff'+PROFILE).encode()})
                                expect(submit).to_be_disabled();expect(submit).to_have_text('Читаем файл…')
                                expect(page.locator('#awg-file-status')).to_contain_text('Файл прочитан');expect(submit).to_be_enabled()
                                page.evaluate('()=>{File.prototype.text=window.__fileText}')
                                assert page.locator('#awg-template-text').input_value()==PROFILE
                                # Network error before server receives the request: the button is restored and receipt remains unknown.
                                def fail_request(route):
                                    if route.request.method=='POST' and 'action=awg_template' in (route.request.post_data or ''):route.abort('failed')
                                    else:route.continue_()
                                page.route('http://127.0.0.1:8790/',fail_request)
                                submit.click();expect(page.locator('#awg-feedback')).to_contain_text('Ответ не получен')
                                expect(submit).to_have_text('Проверить и сохранить');expect(submit).to_be_enabled();expect(page.locator('#awg-check-receipt')).to_be_visible()
                                page.unroute('http://127.0.0.1:8790/',fail_request);assert not awgobj.probe()['template']
                                # Actual AbortController timeout on deliberately stalled browser request.
                                page.evaluate("()=>{window.__timer=setTimeout;window.setTimeout=(fn,ms,...a)=>window.__timer(fn,ms===25000?150:ms,...a)}")
                                def delayed_request(route):
                                    if route.request.method=='POST' and 'action=awg_template' in (route.request.post_data or ''):
                                        time.sleep(.45)
                                        try:route.abort('timedout')
                                        except Exception:pass
                                    else:route.continue_()
                                page.route('http://127.0.0.1:8790/',delayed_request)
                                submit.click();expect(page.locator('#awg-feedback')).to_contain_text('Ответ не получен')
                                expect(submit).to_have_text('Проверить и сохранить');expect(submit).to_be_enabled();page.unroute('http://127.0.0.1:8790/',delayed_request)
                                page.evaluate('()=>{window.setTimeout=window.__timer}')
                                # Cancel an in-flight browser wait without claiming server rollback. The drawer closes and leaves a receipt check.
                                page.route('http://127.0.0.1:8790/',delayed_request)
                                page.evaluate("()=>{document.querySelector('#awg-template-form [type=submit]').click();setTimeout(()=>document.getElementById('awg-template-cancel').click(),50)}")
                                expect(page.locator('#awg-template')).to_be_hidden();expect(page.locator('#awg-feedback')).to_contain_text('Ожидание отменено')
                                expect(submit).to_have_text('Проверить и сохранить');expect(page.locator('#awg-check-receipt')).to_be_visible()
                                page.unroute('http://127.0.0.1:8790/',delayed_request);assert not awgobj.probe()['template']
                                page.locator('#awg-configure').click();page.locator('#awg-template-file').set_input_files({'name':'test.conf','mimeType':'text/plain','buffer':PROFILE.encode()})
                                expect(page.locator('#awg-file-status')).to_contain_text('Файл прочитан');expect(submit).to_be_enabled()
                                # Server commits metadata but browser loses reply; local receipt proves exact successful request.
                                def lose_reply(route):
                                    if route.request.method=='POST' and 'action=awg_template' in (route.request.post_data or ''):
                                        actual=route.fetch();assert actual.status==200,actual.status;route.abort('failed')
                                    else:route.continue_()
                                page.route('http://127.0.0.1:8790/',lose_reply)
                                submit.click();expect(page.locator('#awg-feedback')).to_contain_text('Конфигурация сохранена')
                                expect(page.locator('#awg-template-status')).to_have_text('Конфигурация подтверждена')
                                expect(page.locator('#awg-template')).to_be_hidden();expect(submit).to_have_text('Проверить и сохранить')
                                assert not fake.writes;page.unroute('http://127.0.0.1:8790/',lose_reply)
                                print('Browser template blank / file fallback / network timeout / cancel / exact receipt PASS',flush=True)
                                expect(page.locator('#pair-setup')).to_be_hidden();expect(page.locator('#pair-form input[name=name]')).to_have_value('Мой Pixel')
                                page.locator('#pair-form button[type=submit]').click()
                                expect(page.locator('#pair-list')).to_contain_text('Мой Pixel · Владелец')
                                assert page.locator('#pair-result').count()==0;assert page.locator('#pair-list .pair-card').count()==1;assert page.locator('#pair-list .pair-card .pair-key-actions button').count()==2;expect(page.locator('#pair-list .pair-card').get_by_role('button',name='Копировать LTE')).to_be_hidden();expect(page.locator('#pair-list .pair-card').get_by_role('button',name='Конфиг',exact=True)).to_be_hidden()
                                expect(page.locator('#pair-list')).to_contain_text('LTE · МТС и Толк');expect(page.locator('#pair-list')).to_contain_text('Wi-Fi')
                                assert len(m.load()['users'])==3 and len(fake.writes)==1
                                assert page.locator('#pair-list').get_by_role('button',name='Удалить',exact=True).count()==0
                                assert page.locator('#pair-list').get_by_role('button',name='Блокировать',exact=True).count()==0
                                page.screenshot(path=str(out/'paired-owner-320.png'),full_page=False)
                                uid=next(iter(m.paired_access.records(state)))
                                original_ring=m.RING.read_bytes()
                                card=page.locator('#pair-list .pair-card')
                                expect(card.get_by_role('button',name='Копировать',exact=True)).to_be_visible()
                                expect(card.get_by_role('button',name='QR-код',exact=True)).to_be_visible()
                                expect(card.locator('.pair-summary')).to_contain_text('Толк · не проверен')
                                expect(card.get_by_role('button',name='Я проверил LTE и Wi-Fi')).to_have_count(0)
                                # User-approved export under exact MTS proof even when reserve inventory is unavailable.
                                result=page.evaluate("async id=>{let r=await fetch('/',{method:'POST',headers:{Accept:'application/json','Content-Type':'application/x-www-form-urlencoded'},body:new URLSearchParams({csrf:'test',action:'pair_export',id})});let d=await r.json();let x=JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(d.uri.split('/').pop().replace(/-/g,'+').replace(/_/g,'/')),c=>c.charCodeAt(0))));return [r.status,Object.keys(x).sort()]}",uid)
                                assert result==[200,['lte','v','wifi']]
                                attested=page.evaluate("async id=>{let r=await fetch('/',{method:'POST',headers:{Accept:'application/json','Content-Type':'application/x-www-form-urlencoded'},body:new URLSearchParams({csrf:'test',action:'pair_attest',id,proof:'tested_both'})});return r.status}",uid)
                                assert attested==400 and not m.paired_access.records(state)[uid]['tested']
                                page.evaluate("()=>{Object.defineProperty(navigator,'clipboard',{value:{writeText:async t=>{window.__unknownCopied=t.startsWith('obhodus://import/v1/')}},configurable:true})}")
                                card.get_by_role('button',name='Копировать',exact=True).click()
                                expect(page.locator('#pair-feedback')).to_contain_text('Ключ скопирован')
                                assert page.evaluate('window.__unknownCopied===true')
                                card.get_by_role('button',name='QR-код',exact=True).click()
                                expect(page.locator('#pair-qr-image')).to_be_visible()
                                assert page.locator('#pair-qr-image').evaluate('async e=>{await e.decode();return e.naturalWidth>1}')
                                page.locator('#pair-close').click()
                                page.screenshot(path=str(out/'lte-unverified-export-320.png'),full_page=False)
                                # MTS confirmation lost: combined must fail, Wi-Fi-only remains an explicit option.
                                m.record_pending()
                                card.get_by_role('button',name='Копировать',exact=True).click()
                                expect(card.get_by_role('button',name='Синхронизировать LTE')).to_be_visible()
                                page.evaluate("()=>{Object.defineProperty(navigator,'clipboard',{value:{writeText:async t=>{const x=JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(t.split('/').pop().replace(/-/g,'+').replace(/_/g,'/')),c=>c.charCodeAt(0))));window.__wifiOnly=x.v===1&&typeof x.wifi==='string'&&!('lte' in x)}},configurable:true})}")
                                card.get_by_role('button',name='Копировать только Wi-Fi').click()
                                expect(page.locator('#pair-feedback')).to_contain_text('только Wi-Fi')
                                assert page.evaluate('window.__wifiOnly===true')
                                # Simulate matching reserve inventory; MTS confirmation is actually reloaded with exact acknowledgement.
                                reserve['sync']=True
                                card.get_by_role('button',name='Синхронизировать LTE').click()
                                expect(card.get_by_role('button',name='Копировать',exact=True)).to_be_visible()
                                assert m.confirmed() and m.RING.read_bytes()==original_ring and len(fake.writes)==1
                                page.evaluate("()=>{Object.defineProperty(navigator,'clipboard',{value:{writeText:async t=>{window.__validKey=t.startsWith('obhodus://import/v1/')}},configurable:true})}")
                                page.locator('#pair-list .pair-card').get_by_role('button',name='Копировать',exact=True).click()
                                expect(page.locator('#pair-feedback')).to_contain_text('Ключ скопирован')
                                assert page.evaluate('window.__validKey===true')
                                for clipboard in ("{writeText:async()=>{throw Error('denied')}}","undefined"):
                                    page.evaluate("v=>{Object.defineProperty(navigator,'clipboard',{value:eval('('+v+')'),configurable:true});document.execCommand=()=>false}",clipboard)
                                    page.locator('#pair-list .pair-card').get_by_role('button',name='Копировать',exact=True).click()
                                    expect(page.locator('#pair-secret')).to_be_visible()
                                    assert page.locator('#pair-secret').input_value().startswith('obhodus://import/v1/')
                                    expect(page.locator('#pair-local-feedback')).to_contain_text('Автокопирование недоступно')
                                    assert page.locator('#pair-secret').evaluate('e=>e.selectionStart===0 && e.selectionEnd===e.value.length')
                                    page.locator('#pair-close').click()
                                    assert page.locator('#pair-secret').input_value()==''
                                page.evaluate("()=>{Object.defineProperty(navigator,'clipboard',{value:{writeText:async()=>{}},configurable:true})}")
                                # Export endpoint is authenticated, CSRF protected and never cacheable.
                                response=page.evaluate("""async id=>{let r=await fetch('/',{method:'POST',headers:{Accept:'application/json','Content-Type':'application/x-www-form-urlencoded'},body:new URLSearchParams({csrf:'bad',action:'pair_export',id})});return [r.status,r.headers.get('Cache-Control')]}""",next(iter(m.paired_access.records(state))))
                                assert response==[403,'no-store']

                                page.locator('#pair-list .pair-card .pair-key-actions').get_by_role('button',name='QR-код',exact=True).click()
                                expect(page.locator('#pair-qr-image')).to_be_visible()
                                assert page.locator('#pair-qr-image').evaluate('async e=>{await e.decode();return e.naturalWidth>1}')
                                page.locator('#pair-close').click()
                                reserve['sync']=False
                                page.locator('#pair-list .pair-card').get_by_role('button',name='Копировать',exact=True).click()
                                expect(page.locator('#pair-feedback')).to_contain_text('не совпадают')
                                expect(page.locator('#pair-list .pair-card').get_by_role('button',name='Синхронизировать LTE')).to_be_visible()
                                reserve['sync']=True
                                page.locator('#pair-list .pair-card').get_by_role('button',name='Синхронизировать LTE').click()
                                expect(page.locator('#pair-list .pair-card').get_by_role('button',name='Копировать',exact=True)).to_be_visible()
                                page.locator('#pair-list .pair-more summary').click();page.locator('#pair-list').get_by_role('button',name='Копировать LTE',exact=True).click()
                                expect(page.locator('#pair-export')).to_be_visible();uri=page.locator('#pair-secret').input_value();assert uri.startswith('olcrtc-bundle://v1?')
                                page.locator('#pair-close').click();page.locator('#pair-list').get_by_role('button',name='Конфиг',exact=True).click()
                                expect(page.locator('#pair-export')).to_be_visible();assert NEW_PRIV in page.locator('#pair-secret').input_value()
                                with page.expect_download() as downloaded:page.locator('#pair-save').click()
                                assert NEW_PRIV in Path(downloaded.value.path()).read_text()
                                page.locator('#pair-qr').click();expect(page.locator('#pair-qr-image')).to_be_visible();assert page.locator('#pair-qr-image').evaluate('async e=>{await e.decode();return e.naturalWidth>1}')
                                page.locator('nav a[href="#home"]').click();expect(page.locator('#pair-export')).to_be_hidden();assert page.locator('#pair-secret').input_value()==''
                                page.locator('nav a[href="#access"]').click();expect(page.locator('#pair-list')).to_contain_text('Мой Pixel')
                                # Direct HTTP owner guard and pre-test legacy retirement guard.
                                uid=next(iter(m.paired_access.records(state)))
                                def direct(op,id):return page.evaluate("async ([op,id])=>{let r=await fetch('/',{method:'POST',headers:{Accept:'application/json','Content-Type':'application/x-www-form-urlencoded'},body:new URLSearchParams({csrf:'test',action:op,id})});return r.status}",[op,id])
                                assert direct('awg_delete',uid)==400 and direct('delete',uid)==400 and direct('delete',guest['id'])==400
                                page.once('dialog',lambda dialog:dialog.accept());page.get_by_role('button',name='Я проверил LTE и Wi-Fi').click()
                                expect(page.locator('#pair-list')).to_contain_text('Профили проверены владельцем')
                                # Independent LTE-only user still works through the single form.
                                page.locator('#pair-open').click();page.locator('#pair-form input[name=name]').fill('Гость LTE');page.locator('#pair-form input[value=lte]').check();page.locator('#pair-form button[type=submit]').click()
                                expect(page.locator('#pair-list')).to_contain_text('Гость LTE');assert len(m.load()['users'])==4 and len(fake.writes)==1
                                card=page.locator('#pair-list .pair-card').filter(has_text='Гость LTE')
                                card.locator('.pair-more summary').click();page.once('dialog',lambda dialog:dialog.accept());card.get_by_role('button',name='Блокировать',exact=True).click();expect(card).to_contain_text('Заблокирован');expect(card.get_by_role('button',name='Копировать',exact=True)).to_have_count(0);assert card.locator('.pair-more').get_attribute('open') is not None;page.screenshot(path=str(out/'blocked-320.png'),full_page=False)
                                card.get_by_role('button',name='Разблокировать',exact=True).click();expect(card).to_contain_text('МТС подтверждён')
                                fake.new_private=key(11);fake.new_public=key(12)
                                page.locator('#pair-open').click();page.locator('#pair-form input[name=name]').fill('Гость Wi-Fi');page.locator('#pair-form input[value=wifi]').check();page.locator('#pair-form button[type=submit]').click()
                                wifi=page.locator('#pair-list .pair-card').filter(has_text='Гость Wi-Fi')
                                expect(wifi).to_contain_text('Wi-Fi');expect(wifi).not_to_contain_text('LTE · МТС и Толк')
                                expect(wifi.get_by_role('button',name='Конфиг',exact=True)).to_be_hidden()
                                assert len(m.load()['users'])==4 and len(fake.writes)==2

                            expect(page.locator('#pair-list')).to_contain_text('Мой Pixel · Владелец')
                            assert page.locator('#pair-list .pair-card .pair-key-actions button').count()==6
                            page.wait_for_timeout(450)
                            selection=page.locator('#dock .nav-selection').bounding_box();active_slot=page.locator('nav a[href="#access"]').bounding_box()
                            assert abs(selection['x']-active_slot['x'])<3,(selection,active_slot)
                            page.screenshot(path=str(out/f'paired-{width}.png'),full_page=False)
                            if width==1280:
                                # No automatic retirement: explicitly chosen old guest only.
                                assert any(u['id']==guest['id'] for u in m.load()['users'])
                                reserve['sync']=True
                                preview=m.legacy_lte_bulk()
                                assert preview['count']==1
                                assert_stale_bulk()
                                assert any(u['id']==guest['id'] for u in m.load()['users'])
                                result=m.legacy_lte_bulk(preview['token'])
                                assert result['count']==1, result
                                assert all(u['owner'] or u['id'] in m.paired_access.records(state) for u in m.load()['users'])
                                assert not any(u['id']==guest['id'] for u in m.load()['users'])
                                assert any(u['owner'] for u in m.load()['users'])
                                # Real mobile removal, after the three-width baseline snapshots.
                                page.set_viewport_size({'width':320,'height':700})
                                pairs=m.paired_access.records(state)
                                lte_uid=next(k for k,v in pairs.items() if v['name']=='Гость LTE')
                                wifi_uid=next(k for k,v in pairs.items() if v['name']=='Гость Wi-Fi')
                                own_uid=next(k for k,v in pairs.items() if v['owner'])
                                def reload_access():
                                    page.locator('nav a[href="#home"]').click();page.locator('nav a[href="#access"]').click()
                                    expect(page.locator('#pair-list')).to_contain_text('Мой Pixel')
                                    expect(page.locator('#pair-list')).to_have_attribute('aria-busy','false')
                                # Existing orphan from .31: backend deletion already succeeded.
                                awgobj.revoke(wifi_uid);reload_access()
                                orphan=page.locator('#pair-list .pair-card').filter(has_text='Гость Wi-Fi')
                                expect(orphan).to_be_visible();expect(orphan.get_by_role('button',name='Удалить пользователя')).to_be_visible()
                                before=len(fake.writes);page.once('dialog',lambda dialog:dialog.accept());orphan.get_by_role('button',name='Удалить пользователя').click()
                                expect(orphan).to_have_count(0);assert len(fake.writes)==before and m.paired_access.deletions(state)[wifi_uid]['phase']=='archived'
                                # Known reserve mismatch: MTS deletion occurs, card remains retryable.
                                reserve['sync']=False;card=page.locator('#pair-list .pair-card').filter(has_text='Гость LTE')
                                card.locator('.pair-more summary').click();page.once('dialog',lambda dialog:dialog.accept());card.get_by_role('button',name='Удалить пользователя').click()
                                expect(card.get_by_role('button',name='Повторить удаление')).to_be_visible()
                                assert not any(u['id']==lte_uid for u in m.load()['users'])
                                page.screenshot(path=str(out/'deletion-pending-320.png'),full_page=False)
                                # Missing inventory is preserved as an explicit unverified archive.
                                reserve['sync']=None;page.once('dialog',lambda dialog:dialog.accept());card.get_by_role('button',name='Повторить удаление').click()
                                expect(card).to_have_count(0);assert m.paired_access.deletions(state)[lte_uid]['reserve']=='unverified'
                                # Both protocols: Wi-Fi transaction failure keeps existing peer and a visible retry card.
                                fake.new_private=key(41);fake.new_public=key(42);new=m.paired_registry().issue('9'*32,'Тест удаления','both',False)['id']
                                reserve['sync']=True;reload_access();partial=page.locator('#pair-list .pair-card').filter(has_text='Тест удаления')
                                expect(partial).to_be_visible();fake.fail=True
                                partial.locator('.pair-more summary').click();page.once('dialog',lambda dialog:dialog.accept());partial.get_by_role('button',name='Удалить пользователя').click()
                                expect(partial.get_by_role('button',name='Повторить удаление')).to_be_visible()
                                assert awgobj.has_client(new) and not any(u['id']==new for u in m.load()['users'])
                                fake.fail=False;page.once('dialog',lambda dialog:dialog.accept());partial.get_by_role('button',name='Повторить удаление').click()
                                expect(partial).to_have_count(0);assert not awgobj.has_client(new)
                                # Owner cannot be deleted even by a direct request.
                                proof=page.evaluate("async id=>{let r=await fetch('/',{method:'POST',headers:{Accept:'application/json','Content-Type':'application/x-www-form-urlencoded'},body:new URLSearchParams({csrf:'test',action:'pair_delete',id,proof:'delete_user'})});return r.status}",own_uid)
                                assert proof==400 and own_uid not in m.paired_access.deletions(state)
                                expect(page.locator('#pair-list .pair-card')).to_have_count(1)
                                page.locator('#pair-global-more > summary').click();page.locator('#pair-archive > summary').click()
                                expect(page.locator('#pair-archive-list')).to_contain_text('Контур.Толк не подтвердил отзыв')
                                page.screenshot(path=str(out/'deletion-archive-320.png'),full_page=False)
                            assert not errors,errors
                            print('Paired browser',width,height,'PASS',flush=True)
                            context.close()
                    browser.close()
            finally:
                srv.shutdown();srv.server_close()
if __name__=='__main__': main()
