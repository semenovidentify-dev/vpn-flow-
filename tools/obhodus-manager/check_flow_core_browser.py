#!/usr/bin/env python3
"""Real Chromium at phone and desktop widths using the actual Manager HTTP handler.
Synthetic credentials and mocked service acknowledgements only; no live VPN.
"""
import json, tempfile, threading, time
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch
from playwright.sync_api import sync_playwright, expect
import manager as m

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
                    browser=p.chromium.launch(headless=True)
                    for width,height in [(390,844),(360,800),(1280,900)]:
                        context=browser.new_context(viewport={'width':width,'height':height},http_credentials={'username':'admin','password':'fixture'})
                        page=context.new_page();errors=[]
                        page.on('pageerror',lambda error:errors.append(str(error)))
                        page.goto('http://127.0.0.1:8790/#home')
                        expect(page.locator('#flow-core-ip')).to_have_text('8.8.4.4')
                        expect(page.locator('#flow-core-dns')).to_have_text('DNS совпадает')
                        expect(page.locator('#flow-core-dns')).to_have_attribute('data-state','good')
                        expect(page.locator('.flow-core a')).to_have_attribute('href',m.PLAY2GO_SERVICE_PREFIX+'123456')
                        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'),width
                        for loc in (page.locator('.flow-core a'),page.locator('#flow-core-check')):
                            assert loc.bounding_box()['height']>=44
                        print('size',width,height,'fit',page.locator('html').get_attribute('data-home-fits'),'card',page.locator('.flow-core').bounding_box(),flush=True)
                        page.screenshot(path=str(out/f'flow-core-{width}.png'),full_page=False)
                        prev=health.call_count
                        page.locator('#flow-core-check').click()
                        expect(page.locator('#flow-core-dns')).to_have_text('DNS совпадает')
                        assert health.call_count==prev+1
                        page.locator('nav a[href="#access"]').click()
                        expect(page.locator('.flow-core')).to_be_hidden()
                        page.locator('nav a[href="#home"]').click()
                        expect(page.locator('.flow-core')).to_be_visible()
                        assert health.call_count==prev+1, 'No additional polling'
                        assert not errors, errors
                        context.close()
                    browser.close()
            finally:
                srv.shutdown();srv.server_close()
if __name__=='__main__': main()
