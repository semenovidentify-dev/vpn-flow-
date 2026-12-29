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
from test_awg_manager import Fake,PROFILE,NEW_PRIV
import awg_manager as awg
from urllib.request import Request,urlopen
from urllib.parse import urlencode
import base64

def bundle(key):
    return 'olcrtc-bundle://v1?mts=https%3A%2F%2Fmy.mts-link.ru%2Fj%2F123%2F456&ktalk=https%3A%2F%2Ffixture.ktalk.ru%2Ftest-room&key='+key+'&name=LTE-Permanent'

def main():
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
                            page.locator('nav a[href="#awg"]').click()
                            expect(page.locator('#awg-status')).to_have_text('Интерфейс работает')
                            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'),width
                            assert NEW_PRIV not in page.content()
                            expect(page.locator('#awg-issue')).to_be_visible()
                            assert page.locator('#awg-issue').bounding_box()['height']>=44
                            assert not page.locator('#awg-details').evaluate('(n)=>n.open')
                            page.screenshot(path=str(out/f'awg-initial-{width}.png'),full_page=False)
                            if width==320:
                                expect(page.locator('#awg-template')).to_be_hidden()
                                page.locator('#awg-issue').click()
                                expect(page.locator('#awg-template')).to_be_visible()
                                page.screenshot(path=str(out/f'awg-template-{width}.png'),full_page=False)
                                page.locator('#awg-template details summary').click()
                                page.locator('#awg-template-text').fill('bad profile')
                                page.locator('#awg-template-form button').click()
                                expect(page.locator('#awg-feedback')).not_to_be_empty()
                                assert not fake.writes
                                expect(page.locator('#awg-template')).to_be_visible()
                                page.locator('#awg-template-file').set_input_files({'name':'test.conf','mimeType':'text/plain','buffer':PROFILE.encode()})
                                expect(page.locator('#awg-file-status')).to_contain_text('Файл выбран')
                                assert page.locator('#awg-template-text').input_value()==PROFILE
                                page.locator('#awg-template-form button').click()
                                expect(page.locator('#awg-create')).to_be_visible()
                                page.screenshot(path=str(out/f'awg-name-{width}.png'),full_page=False)
                                page.locator('#awg-create-form input[name=name]').fill('Pixel 10')
                                page.locator('#awg-create-form button').click()
                                expect(page.locator('#awg-config')).to_be_visible()
                                assert NEW_PRIV in page.locator('#awg-config').input_value()
                                expect(page.locator('#awg-export-title')).to_have_text('Ключ готов: Pixel 10')
                                expect(page.locator('#awg-export-qr')).to_be_visible()
                                expect(page.locator('#awg-copy')).to_be_visible()
                                expect(page.locator('#awg-save')).to_be_visible()
                                page.screenshot(path=str(out/f'awg-created-{width}.png'),full_page=False)
                                with page.expect_download() as downloaded: page.locator('#awg-save').click()
                                assert downloaded.value.suggested_filename=='Obhodus-Pixel-10.conf'
                                assert NEW_PRIV in Path(downloaded.value.path()).read_text()
                                page.locator('#awg-copy').click()
                                expect(page.locator('#awg-feedback')).not_to_be_empty()
                                page.locator('#awg-export-qr').click()
                                expect(page.locator('#awg-qr')).to_be_visible()
                                page.wait_for_function('document.getElementById("awg-qr").naturalWidth>0')
                                page.locator('#awg-hide').click()
                                expect(page.locator('#awg-export')).to_be_hidden()
                                expect(page.locator('#awg-list')).to_contain_text('Pixel 10')
                                page.locator('#awg-list').get_by_role('button',name='QR-код',exact=True).click()
                                expect(page.locator('#awg-qr')).to_be_visible()
                                page.wait_for_function('document.getElementById("awg-qr").naturalWidth>0')
                                page.locator('#awg-hide').click()
                                page.get_by_role('button',name='Конфиг',exact=True).click()
                                expect(page.locator('#awg-config')).to_be_visible()
                                assert NEW_PRIV in page.locator('#awg-config').input_value()
                                # No re-export or QR secret remains on navigation.
                                page.locator('nav a[href="#home"]').click()
                                expect(page.locator('#awg-export')).to_be_hidden()
                                assert page.locator('#awg-config').input_value()==''
                                page.locator('nav a[href="#awg"]').click()
                                expect(page.locator('#awg-list')).to_contain_text('Pixel 10')
                                expect(page.locator('#awg-list')).to_contain_text('↓ 2 КБ · ↑ 1 КБ')
                                page.once('dialog',lambda dialog:dialog.accept())
                                page.locator('#awg-list').get_by_role('button',name='Блокировать',exact=True).click()
                                expect(page.locator('#awg-list')).to_contain_text('Заблокирован')
                                assert page.locator('#awg-list').get_by_role('button',name='Конфиг',exact=True).count()==0
                                page.screenshot(path=str(out/'awg-blocked-320.png'),full_page=False)
                                page.locator('nav a[href="#home"]').click();page.locator('nav a[href="#awg"]').click()
                                expect(page.locator('#awg-list')).to_contain_text('Заблокирован')
                                page.locator('#awg-list').get_by_role('button',name='Разблокировать',exact=True).click()
                                expect(page.locator('#awg-list')).to_contain_text('Доступ открыт')
                                page.locator('#awg-list').get_by_role('button',name='Конфиг',exact=True).click()
                                expect(page.locator('#awg-config')).to_be_visible()
                                assert NEW_PRIV in page.locator('#awg-config').input_value()
                                page.locator('#awg-hide').click()
                                fake.transfer_fail=True
                                page.locator('#awg-details summary').click();page.locator('#awg-refresh').click()
                                expect(page.locator('#awg-list')).to_contain_text('Трафик: недоступно')
                                expect(page.locator('#awg-status')).to_have_text('Интерфейс работает')
                                fake.transfer_fail=False;page.locator('#awg-refresh').click()
                                expect(page.locator('#awg-list')).to_contain_text('↓ 2 КБ · ↑ 1 КБ')
                                page.locator('#awg-details summary').click()
                            if width!=320:
                                page.locator('#awg-issue').click()
                                expect(page.locator('#awg-create')).to_be_visible()
                                expect(page.locator('#awg-template')).to_be_hidden()
                                page.locator('#awg-wizard-cancel').click()
                                expect(page.locator('#awg-issue')).to_be_visible()
                                expect(page.locator('#awg-prior')).to_contain_text('Закрытый ключ не сохранён')
                                assert page.locator('#awg-prior').get_by_role('button',name='Конфиг',exact=True).count()==0
                                assert page.locator('#awg-prior').get_by_role('button',name='Отозвать старый ключ',exact=True).count()==1
                            page.wait_for_timeout(450)
                            selection=page.locator('#dock .nav-selection').bounding_box(); active_slot=page.locator('nav a[href="#awg"]').bounding_box()
                            assert abs(selection['x']-active_slot['x'])<3,(selection,active_slot)
                            page.screenshot(path=str(out/f'awg-{width}.png'),full_page=False)
                            if width==1280:
                                page.once('dialog',lambda dialog:dialog.accept())
                                page.get_by_role('button',name='Удалить',exact=True).click()
                                expect(page.locator('#awg-feedback')).to_have_text('Ключ удалён.')
                                expect(page.locator('#awg-list')).not_to_contain_text('Pixel 10')
                            assert not errors,errors
                            print('AWG browser',width,height,'PASS',flush=True)
                            context.close()
                    browser.close()
            finally:
                srv.shutdown();srv.server_close()
if __name__=='__main__': main()
