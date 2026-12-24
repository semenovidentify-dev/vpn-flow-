#!/usr/bin/env python3
"""Controlled CDP rendering/CPU comparison of synthetic Manager swipe fixtures."""
import json, tempfile, threading, time, sys, statistics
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
            m.atomic(state/'vps-billing.json',json.dumps({'service':'123456','due':(today+timedelta(days=9)).isoformat(),'amount':'560'}))
            m.publish_snapshot(stats,{},reserve=reserve)
            srv=m.ThreadingHTTPServer(('127.0.0.1',8790),m.Handler); srv.password='fixture'; srv.csrf='test'
            threading.Thread(target=srv.serve_forever,daemon=True).start()
            try:
                with sync_playwright() as p:
                    browser=p.chromium.launch(headless=True)
                    context=browser.new_context(viewport={'width':390,'height':844},device_scale_factor=1,is_mobile=True,has_touch=True,http_credentials={'username':'admin','password':'fixture'})
                    page=context.new_page()
                    requests=[]
                    page.on('request',lambda r:requests.append(r.url.split('?view=')[-1]) if '?view=snapshot' in r.url else None)
                    page.goto('http://127.0.0.1:8790/#home')
                    expect(page.locator('html')).to_have_attribute('data-home-fits','yes')
                    page.wait_for_timeout(800)
                    session=context.new_cdp_session(page)
                    session.send('Performance.enable')
                    def metrics():
                        return {v['name']:v['value'] for v in session.send('Performance.getMetrics')['metrics']}
                    def drag(x,dx,screen):
                        session.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[{'x':x,'y':185,'id':1}]})
                        for i in range(1,21):
                            session.send('Input.dispatchTouchEvent',{'type':'touchMove','touchPoints':[{'x':x+dx*i/20,'y':185,'id':1}]})
                            time.sleep(.007)
                        session.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]})
                        expect(page.locator('html')).to_have_attribute('data-active-screen',screen)
                        expect(page.locator('[data-swipe-moving]')).to_have_count(0)
                    def segment(name, action):
                        events=[]; done=[]
                        session.on('Tracing.dataCollected',lambda e: events.extend(e['value']))
                        session.on('Tracing.tracingComplete',lambda e:done.append(True))
                        prior=metrics(); reqs=len(requests); start=time.perf_counter()
                        session.send('Tracing.start',{'categories':'devtools.timeline,disabled-by-default-devtools.timeline.frame,blink,cc','options':'record-as-much-as-possible'})
                        action()
                        session.send('Tracing.end')
                        for _ in range(60):
                            if done: break
                            page.wait_for_timeout(50)
                        assert done,'trace incomplete'
                        after=metrics(); elapsed=time.perf_counter()-start
                        relevant=('TaskDuration','ScriptDuration','LayoutDuration','RecalcStyleDuration','LayoutCount','RecalcStyleCount','JSHeapUsedSize')
                        totals={}
                        for e in events:
                            n=e.get('name')
                            if n in ('Paint','RasterTask','DrawFrame','CompositeLayers','Layout','UpdateLayoutTree','EventDispatch','UpdateLayer','Commit','BeginMainThreadFrame'):
                                row=totals.setdefault(n,{'count':0,'inclusive_ms':0.0})
                                row['count']+=1
                                if e.get('ph')=='X':row['inclusive_ms']+=e.get('dur',0)/1000
                        return {'segment':name,'elapsed_s':round(elapsed,3),'snapshot_requests':len(requests)-reqs,'metrics':{k:round(after.get(k,0)-prior.get(k,0),6) for k in relevant},'trace':totals}
                    # Fixed dock, same exact UI and target, alternating actual blur8 vs opaque test-only override.
                    page.set_viewport_size({'width':390,'height':600})
                    page.locator('nav a[href="#access"]').click()
                    expect(page.locator('html')).to_have_attribute('data-active-screen','access')
                    page.locator('.user > details').last.locator(':scope > summary').click()
                    page.evaluate('window.scrollTo(0,0)')
                    assert page.evaluate('document.scrollingElement.scrollHeight>innerHeight+100')
                    def scroll_batch():
                        for j in range(5):
                            page.evaluate('scrollTo(0,0)')
                            session.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[{'x':180,'y':450,'id':4}]})
                            for i in range(1,21):
                                session.send('Input.dispatchTouchEvent',{'type':'touchMove','touchPoints':[{'x':180,'y':450-210*i/20,'id':4}]})
                                time.sleep(.007)
                            session.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]})
                            page.wait_for_timeout(120)
                            assert page.evaluate('scrollY')>0
                    rows=[]
                    for mode in ('glass','opaque','opaque','glass'):
                        override=None
                        if mode=='opaque':
                            override=page.add_style_tag(content='#dock .manager-nav{backdrop-filter:none!important;-webkit-backdrop-filter:none!important;background:#fff!important}')
                        page.evaluate('scrollTo(0,0)')
                        page.wait_for_timeout(250)
                        css=page.locator('#dock .manager-nav').evaluate('e=>getComputedStyle(e).backdropFilter')
                        assert css==('blur(8px)' if mode=='glass' else 'none'),css
                        rows.append(segment(mode,scroll_batch))
                        if override: override.evaluate('e=>e.remove()')
                    result={'version':'1.3.19','dock_scroll':rows,'note':'Controlled synthetic desktop Chromium proxy, exact same UI and swipe script. Opaque variant is test-only; no production CSS changes.'}
                    output=Path(sys.argv[2]) if len(sys.argv)>2 else Path('dock-perf.json')
                    output.write_text(json.dumps(result,indent=2))
                    print(json.dumps(result))
                    session.detach(); context.close(); browser.close()
            finally: srv.shutdown(); srv.server_close()
if __name__=='__main__': main()
