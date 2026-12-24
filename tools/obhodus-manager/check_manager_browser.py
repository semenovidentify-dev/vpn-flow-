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
            m.atomic(state/'vps-billing.json',json.dumps({'service':'123456','due':(today+timedelta(days=9)).isoformat(),'amount':'560'}))
            m.publish_snapshot(stats,{},reserve=reserve)
            srv=m.ThreadingHTTPServer(('127.0.0.1',8790),m.Handler); srv.password='fixture'; srv.csrf='test'
            threading.Thread(target=srv.serve_forever,daemon=True).start()
            try:
                with sync_playwright() as p:
                    browser=p.chromium.launch(headless=True)
                    context=browser.new_context(viewport={'width':390,'height':844},device_scale_factor=1,color_scheme='dark',http_credentials={'username':'admin','password':'fixture'},permissions=['clipboard-read','clipboard-write'])
                    context.add_init_script("try { localStorage.setItem('obhodus-manager-theme','dark') } catch(e) {}")
                    page=context.new_page()
                    page.on('dialog',lambda dialog:dialog.accept())
                    page.goto('http://127.0.0.1:8790/#home')
                    def capture_scale(tab,width):
                        m=tab.evaluate("""()=>{const s=getComputedStyle(document.body),h=getComputedStyle(document.documentElement);return {viewport:innerWidth,client:document.documentElement.clientWidth,ratio:devicePixelRatio,scale:visualViewport.scale,bodyFont:s.fontSize,bodyWeight:s.fontWeight,family:s.fontFamily,textAdjust:h.webkitTextSizeAdjust,zoom:h.zoom}}""")
                        assert m['viewport']==m['client']==width and m['ratio']==1 and abs(m['scale']-1)<.01,(width,m)
                        assert m['bodyFont']=='16px' and m['bodyWeight']=='400' and m['zoom'] in ('1','normal'),m
                        return m
                    print('CAPTURE CSS PIXELS',capture_scale(page,390))
                    def platform_fonts(tab,selector):
                        session=tab.context.new_cdp_session(tab)
                        session.send('DOM.enable'); session.send('CSS.enable')
                        node=session.send('DOM.querySelector',{'nodeId':session.send('DOM.getDocument')['root']['nodeId'],'selector':selector})['nodeId']
                        fonts=session.send('CSS.getPlatformFontsForNode',{'nodeId':node})['fonts']
                        session.detach()
                        return sorted({f['familyName'] for f in fonts})
                    print('CAPTURE PLATFORM FONTS',platform_fonts(page,'#home-payment-text'))
                    assert page.locator('header').count()==0
                    assert page.locator('#theme-toggle').count()==0
                    assert page.locator('[data-theme-choice]').count()==0
                    assert page.evaluate('document.documentElement.dataset.theme')=='light'
                    assert page.evaluate('getComputedStyle(document.body).backgroundColor')=='rgb(246, 246, 246)'
                    expect(page.locator('html')).to_have_attribute('data-home-fits','yes')
                    page.wait_for_function('window.scrollY<=1')
                    payment_y=page.locator('#home-payment').bounding_box()['y']
                    assert 27<=payment_y<=44,(payment_y,page.evaluate('window.scrollY'))
                    assert page.locator('#home-payment').evaluate('e=>getComputedStyle(e).backgroundColor')=='rgb(215, 255, 62)'
                    payment=page.get_by_role('link',name='Оплатить VPS')
                    expect(payment).to_be_visible()
                    expect(payment).to_have_attribute('title','Оплатить VPS')
                    expect(payment).to_have_attribute('href',m.PLAY2GO_SERVICE_PREFIX+'123456')
                    assert payment.locator('.home-payment-link').inner_text()==''
                    assert payment.locator('.payment-chevron').evaluate('e=>[e.getBoundingClientRect().width,e.getBoundingClientRect().height]')==[36,36]
                    assert payment.locator('.home-payment-link').evaluate('e=>getComputedStyle(e).backgroundColor')=='rgba(0, 0, 0, 0)'
                    assert payment.locator('.home-payment-link').evaluate('e=>getComputedStyle(e).color')=='rgb(129, 143, 86)'
                    assert payment.locator('.payment-chevron').evaluate('e=>getComputedStyle(e).opacity')=='0.5'
                    assert payment.bounding_box()['height']>=44
                    assert payment.locator('a,button').count()==0
                    assert payment.evaluate("""e=>{const b=e.getBoundingClientRect();const title=e.querySelector('.payment-info strong').getBoundingClientRect();
                        return [[title.x+3,title.y+3],[b.left+8,b.top+8]].every(([x,y])=>document.elementFromPoint(x,y).closest('a')===e)}""")

                    def check_nav(width,section):
                        nav=page.locator('#dock .manager-nav')
                        expect(nav).to_be_visible()
                        box=nav.bounding_box()
                        assert abs(box['width']-264)<1 and abs(box['height']-52)<2, (width,box)
                        assert abs(box['x']+box['width']/2-width/2)<1
                        screen=page.locator('main > div[data-screen="'+section+'"]')
                        sb=screen.bounding_box()
                        cards=screen.locator(':scope > section')
                        for card in cards.all():
                            cb=card.bounding_box()
                            assert abs(cb['x']-sb['x'])<=1 and abs(cb['width']-sb['width'])<=1
                            assert card.evaluate('e=>{const s=getComputedStyle(e); return parseFloat(s.borderTopWidth)===0 || s.borderTopColor==="rgba(0, 0, 0, 0)"}')
                        links=nav.locator('a'); assert links.count()==4 and nav.locator('small').count()==0
                        for i,(key,label) in enumerate((('home','Главная'),('access','Доступ'),('traffic','Статистика'),('system','Система'))):
                            link=nav.get_by_role('link',name=label)
                            assert link.get_attribute('href')=='#'+key
                            assert link.get_attribute('title')==label
                            box=link.bounding_box(); assert box['width']>=44 and box['height']>=44
                            assert abs(box['y']-links.first.bounding_box()['y'])<1
                            assert link.locator('svg').evaluate('e=>[e.getBoundingClientRect().width,e.getBoundingClientRect().height]')==[22,22]
                            assert link.locator('svg').get_attribute('viewBox')=='0 0 24 24'
                            bbox=link.locator('svg').evaluate('e=>{const b=e.getBBox();return [b.x,b.y,b.width,b.height]}')
                            assert bbox[0]>=2 and bbox[1]>=2 and bbox[0]+bbox[2]<=22 and bbox[1]+bbox[3]<=22 and abs(bbox[2]-bbox[3])<=3,(key,bbox)
                            assert link.locator('svg').get_attribute('stroke-linecap')=='round'
                            assert link.locator('svg').get_attribute('stroke-linejoin')=='round'
                            assert abs(float(link.locator('svg').evaluate('e=>parseFloat(getComputedStyle(e).strokeWidth)'))-(2.18 if key==section else 1.9))<.05
                        selected=nav.locator('a[aria-current=location]')
                        expect(selected).to_have_attribute('href','#'+section)
                        assert nav.locator('a[aria-current]').count()==1
                        assert nav.locator('.nav-selection').evaluate('e=>getComputedStyle(e,"::before").backgroundColor')=='rgb(236, 236, 236)'
                        for _ in range(40):
                            x=selected.bounding_box(); y=nav.locator('.nav-selection').bounding_box()
                            color=selected.evaluate('e=>getComputedStyle(e).color')
                            if abs(x['x']+x['width']/2-y['x']-y['width']/2)<2 and color=='rgb(19, 19, 19)': break
                            time.sleep(.025)
                        else: raise AssertionError(('selection pill not aligned or color unsettled',section,x,y,color))
                    check_nav(390,'home')
                    def check_home(width):
                        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                        table=page.locator('.home-traffic')
                        expect(table).to_be_visible()
                        assert table.locator('tbody tr').count()==2
                        assert table.locator('thead th').all_text_contents()==['Подключение','Сегодня','7 дней','Всего']
                        assert table.locator('.traffic-caption').count()==0
                        assert page.locator('.today-card').count()==0
                        rows=table.locator('tbody tr')
                        assert rows.nth(0).locator('td').all_text_contents()==['3,1 ГБ','53,3 ГБ','68,1 ГБ']
                        assert rows.nth(1).locator('td').all_text_contents()==['126,0 МБ','126,0 МБ','129,1 МБ']
                        activity=page.locator('.home-activity')
                        expect(activity.get_by_text('С трафиком · 5 мин',exact=True)).to_be_visible()
                        assert activity.locator('.home-activity-row').count()==2
                        expect(activity.locator('[data-live=recent_count]')).to_have_text('1')
                        expect(activity.locator('[data-live=ktalk_recent_count]')).to_have_text('2')
                        assert page.locator('.home-availability').count()==1
                        assert page.locator('.home-availability-row').count()==2
                        assert page.locator('.home-availability-row').last.evaluate('e=>parseFloat(getComputedStyle(e).borderTopWidth)')==0
                        for card in page.locator('#home .tile,#home .home-activity,#home .home-availability').all():
                            assert card.evaluate('e=>getComputedStyle(e).borderTopColor')=='rgba(0, 0, 0, 0)'

                        state1=page.locator('#home [data-live=state]')
                        state2=page.locator('#home [data-live=ktalk_state]')
                        expect(state1).to_have_text('Доступен'); expect(state2).to_have_text('Доступен')
                        def style(node):
                            return node.evaluate('(e)=>{const s=getComputedStyle(e);return [s.color,s.fontSize,parseFloat(s.lineHeight),e.getBoundingClientRect().height,e.scrollWidth,e.clientWidth,s.fontWeight]}')
                        a,b=style(state1),style(state2)
                        assert a[0]==b[0]=='rgb(89, 130, 0)' and a[1]==b[1]==('11px' if width<=360 else '12px')
                        access_style=page.locator('.carrier-status-card .carrier-readings strong').first.evaluate('e=>{const s=getComputedStyle(e);return [s.fontSize,parseFloat(s.lineHeight),s.fontWeight]}')
                        assert [a[1],a[2],a[6]]==[b[1],b[2],b[6]]==access_style,(width,a,b,access_style)
                        assert a[3]<=a[2]+2 and b[3]<=b[2]+2 and a[4]<=a[5]+1 and b[4]<=b[5]+1, (width,a,b)
                        assert table.evaluate('e=>e.getBoundingClientRect().right<=innerWidth')
                        assert table.locator('td').evaluate_all('xs=>xs.every(e=>e.scrollWidth<=e.clientWidth+1)')
                    def check_stats(width):
                        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'),(width,page.evaluate("""()=>[...document.querySelectorAll('#traffic *')].map(e=>[e,e.getBoundingClientRect()]).filter(([e,b])=>b.width&&b.right>innerWidth+1).slice(0,15).map(([e,b])=>[e.tagName,e.className,b.x,b.width,b.right])"""))
                        title=page.locator('#traffic .screen-title')
                        expect(title).to_have_text('Статистика')
                        assert 28<=title.bounding_box()['y']<=44
                        cards=page.locator('#traffic .carrier-stat')
                        assert cards.count()==2
                        for provider,label,totals,periods in (
                            ('mtslink','МТС',['18,1 ГБ','50,0 ГБ'],['3,1 ГБ','53,3 ГБ','53,3 ГБ']),
                            ('ktalk','Толк',['29,1 МБ','100,0 МБ'],['126,0 МБ','126,0 МБ','126,0 МБ'])):
                            card=cards.filter(has=page.get_by_role('heading',name=label,exact=True))
                            assert card.get_attribute('data-provider')==provider
                            assert card.locator('.stats-grid.two strong').all_text_contents()==totals
                            assert card.locator('.compact-history .stats-grid.three strong').all_text_contents()==periods
                            assert card.locator('.history-fold').count()==0
                        chart=page.locator('.shared-history')
                        expect(chart).to_be_visible()
                        assert chart.locator('.chart-legend span').all_text_contents()==['МТС','Толк']
                        assert chart.locator('.shared-day-row').count()==7
                        assert chart.locator('.chart-series-row').count()==14
                        assert chart.locator('[data-live=hist_bytes5]').inner_text()=='50,2 ГБ'
                        assert chart.locator('[data-live=hist_bytes6]').inner_text()=='3,1 ГБ'
                        assert chart.locator('[data-live=ktalk_hist_bytes6]').inner_text()=='126,0 МБ'
                        assert chart.locator('[data-live=hist_bytes0]').inner_text()=='—'
                        assert chart.locator('[data-history-bar="5"]').evaluate('e=>parseFloat(e.style.height)')==100
                        assert 0<chart.locator('[data-ktalk-history-bar="6"]').evaluate('e=>parseFloat(e.style.height)')<1
                        assert chart.locator('[data-chart-day="6"]').get_attribute('aria-pressed')=='true'
                        assert chart.locator('[data-chart-selected=day]').get_attribute('class')=='sr-only'
                        assert chart.locator('.chart-selected > span').count()==2
                        assert chart.locator('.chart-selected > span').last.evaluate('e=>parseFloat(getComputedStyle(e).borderLeftWidth)')==0
                        assert chart.locator('.chart-selected').evaluate('e=>e.scrollWidth<=e.clientWidth+1')
                        expect(chart.locator('[data-chart-selected=mts]')).to_have_text('3,1 ГБ')
                        expect(chart.locator('[data-chart-selected=ktalk]')).to_have_text('126,0 МБ')
                        chart.locator('[data-chart-day="5"]').click()
                        expect(chart.locator('[data-chart-selected=mts]')).to_have_text('50,2 ГБ')
                        expect(chart.locator('[data-chart-selected=ktalk]')).to_have_text('0 Б')
                        chart.locator('[data-chart-day="0"]').click()
                        expect(chart.locator('[data-chart-selected=mts]')).to_have_text('—')
                        expect(chart.locator('[data-chart-selected=ktalk]')).to_have_text('—')
                        chart.locator('[data-chart-day="6"]').click()
                        assert chart.locator('[aria-pressed=true]').count()==1
                        assert chart.locator('[data-history-bar="0"]').get_attribute('data-kind')=='missing'
                        assert chart.locator('[data-ktalk-history-bar="5"]').get_attribute('data-kind')=='zero'
                        assert chart.locator('.chart-vertical').evaluate('e=>e.scrollWidth<=e.clientWidth+1')
                        assert chart.locator('.chart-series-row').evaluate_all('xs=>xs.every(e=>e.scrollWidth<=e.clientWidth+1)')
                        chart.locator('.chart-info summary').click()
                        expect(chart.get_by_text('Общий масштаб',exact=False)).to_be_visible()
                        chart.locator('.chart-info summary').click()
                        network=page.locator('.network-stat')
                        expect(network).to_be_visible()
                        assert network.locator('.stats-grid.three strong').all_text_contents()==['—','—','—']
                        expect(network.get_by_text('Месячный бюджет',exact=True)).to_be_visible()
                        assert network.get_by_text('О трафике VPS',exact=True).count()==0
                        assert page.locator('#traffic .stats-metric').evaluate_all('xs=>xs.every(e=>e.scrollWidth<=e.clientWidth+1)')
                    check_home(390)
                    page.screenshot(path=str(out/'manager-home-forced-light.png'),full_page=True)
                    page.locator('nav a[href="#traffic"]').click()
                    check_nav(390,'traffic');check_stats(390)
                    page.evaluate('window.scrollTo(0,0)')
                    page.screenshot(path=str(out/'manager-traffic-390.png'),full_page=True)
                    page.locator('.shared-history').evaluate("e=>e.scrollIntoView({block:'center',behavior:'instant'})")
                    page.locator('.shared-history').screenshot(path=str(out/'manager-traffic-chart-390.png'))
                    page.evaluate('window.scrollTo(0,0)')
                    page.locator('.shared-history .chart-info summary').click()
                    page.evaluate('window.scrollTo(0,0)')
                    page.screenshot(path=str(out/'manager-traffic-history-390.png'),full_page=True)
                    page.locator('.shared-history .chart-info summary').click()
                    page.locator('nav a[href="#access"]').click()
                    check_nav(390,'access')
                    assert 28<=page.locator('#access h2').first.bounding_box()['y']<=44
                    status_card=page.locator('.carrier-status-card')
                    expect(status_card.locator('.sync-result')).not_to_be_visible()
                    system_sync=page.locator('div[data-screen=system] [data-live=bundle_sync]')
                    expect(system_sync).to_have_text('МТС подтверждены · Толк не проверен')
                    expect(system_sync).not_to_be_visible()
                    assert status_card.locator('[data-live=bundle_sync]').count()==0
                    assert status_card.get_by_text('Подробнее',exact=True).count()==0
                    assert status_card.locator('[data-live=ktalk_sync_short]').count()==0
                    assert status_card.locator('.carrier-status-row').count()==2
                    assert status_card.bounding_box()['height']<=180
                    assert 'раз в минуту' not in status_card.inner_text() and 'автоматически переподключается' not in status_card.inner_text()

                    sync_button=status_card.get_by_role('button',name='Синхронизировать ключи')
                    expect(sync_button).to_have_count(1)
                    expect(sync_button).to_be_visible()
                    ring_before=m.RING.read_bytes()
                    with patch.object(m,'reload_confirm',side_effect=ValueError('fixture rejected ACK')):
                        with page.expect_response(lambda response: response.request.method=='POST' and response.status==400):
                            sync_button.click()
                        page.wait_for_url('**/?synced=*#access',timeout=8000)
                        expect(status_card.locator('#sync-feedback')).to_have_text('Синхронизация не подтверждена')
                        expect(status_card.locator('.sync-result')).to_be_visible()
                    calls_before=len(mocked_cmd.call_args_list)
                    failed_url=page.url
                    with page.expect_response(lambda response: response.request.method=='POST' and response.status==303):
                        sync_button.click()
                    page.wait_for_url(lambda url:url!=failed_url and '?synced=' in url and url.endswith('#access'),timeout=8000)
                    expect(status_card.locator('#sync-feedback')).to_have_text('Ключи МТС синхронизированы')
                    expect(status_card.locator('#sync-feedback')).to_be_visible()
                    expect(status_card.locator('.sync-result')).not_to_be_visible()
                    expect(status_card.locator('#sync-feedback')).not_to_be_visible(timeout=6500)
                    assert m.RING.read_bytes()==ring_before
                    assert [c.args for c in mocked_cmd.call_args_list[calls_before:] if c.args[:2]==('systemctl','kill')]==[('systemctl','kill','--kill-whom=main','--signal=HUP',m.SERVICE)]
                    def assert_actions_aligned(width):
                        nodes=(page.locator('.sync-action button'),page.locator('.create-user summary'),page.locator('.copy-grid button.copy').first)
                        boxes=[node.bounding_box() for node in nodes]
                        assert all(box and abs(box['height']-44)<=1 for box in boxes),(width,boxes)
                        assert max(box['x'] for box in boxes)-min(box['x'] for box in boxes)<=1,(width,boxes)
                        assert max(box['width'] for box in boxes)-min(box['width'] for box in boxes)<=1,(width,boxes)
                        assert page.locator('.carrier-status-card>.carrier-status-row').evaluate_all('xs=>xs.every(e=>parseFloat(getComputedStyle(e).borderTopWidth)===0)')
                    assert_actions_aligned(390)
                    owner_card=page.locator('section.user').filter(has_text='Владелец')
                    guest_card=page.locator('section.user').filter(has_text='Тестовый пользователь')
                    def expect_signals(card,mts,ktalk):
                        expect(card.locator('[data-carrier-state=mtslink]')).to_have_text(mts)
                        expect(card.locator('[data-carrier-state=ktalk]')).to_have_text(ktalk)
                        assert card.locator('[data-carrier-state]').count()==2
                    def assert_user_geometry(card,width,opened):
                        summary=card.locator('details > summary').first
                        name=summary.locator('.username')
                        assert summary.locator('.user-chevron,.avatar').count()==0
                        assert summary.evaluate('e=>e.parentElement.open')==opened
                        assert summary.evaluate('e=>getComputedStyle(e,"::after").display')=='none'
                        assert name.evaluate('e=>getComputedStyle(e).transform')=='none'
                        assert summary.evaluate('e=>getComputedStyle(e).transform')=='none'
                        assert summary.locator('.username *').evaluate_all('xs=>xs.every(e=>getComputedStyle(e).transform==="none")')
                        rb=summary.bounding_box(); nb=name.bounding_box(); cb=card.bounding_box()
                        assert abs(rb['x']-nb['x'])<=1 and nb['width']>=rb['width']-2,(rb,nb)
                        assert nb['x']>=cb['x'] and nb['x']+nb['width']<=cb['x']+cb['width']+1,(cb,nb)
                        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'),width
                        assert card.evaluate('e=>e.scrollWidth<=e.clientWidth+1'),width
                    def check_user_expand(card,width,capture=None):
                        summary=card.locator('details > summary').first
                        assert_user_geometry(card,width,False)
                        summary.focus()
                        summary.press('Enter')
                        assert_user_geometry(card,width,True)
                        summary.press('Enter')
                        assert_user_geometry(card,width,False)
                        summary.click()
                        assert_user_geometry(card,width,True)
                        key=card.locator('.key-details summary')
                        key.click()
                        expect(card.get_by_text('Отпечаток:',exact=False)).to_be_visible()
                        assert_user_geometry(card,width,True)
                        if capture:
                            card.evaluate("e=>e.scrollIntoView({block:'center',behavior:'instant'})")
                            card.screenshot(path=str(out/capture))
                        key.click()
                        summary.click()
                        assert_user_geometry(card,width,False)
                    for card in (owner_card,guest_card):
                        check_user_expand(card,390)
                    expect_signals(owner_card,'Онлайн не проверен','Трафик за 5 мин')
                    expect_signals(guest_card,'Трафик за 5 мин','Онлайн')
                    assert guest_card.locator('[data-user]').inner_text()=='68,1 ГБ'
                    assert guest_card.locator('[data-ktalk-user]').inner_text()=='129,1 МБ'
                    assert owner_card.locator('[data-user]').inner_text()=='—'
                    assert owner_card.locator('[data-ktalk-user]').inner_text()=='—'
                    assert 'Нет данных · МТС, Толк' not in guest_card.inner_text()
                    def assert_copy_neutral(card):
                        button=card.get_by_role('button',name='Копировать ключ')
                        for node in (button,button.locator('.ui-icon')):
                            assert node.evaluate('e=>getComputedStyle(e).color')=='rgb(85, 85, 85)'
                        assert button.evaluate('e=>getComputedStyle(e).backgroundColor')=='rgb(242, 242, 242)'
                    for card in (owner_card,guest_card):
                        assert_copy_neutral(card)
                        button=card.get_by_role('button',name='Копировать ключ')
                        button.hover()
                        assert_copy_neutral(card)
                        button.focus()
                        assert_copy_neutral(card)
                    page.locator('#access h2').first.click()
                    page.screenshot(path=str(out/'manager-access-forced-light.png'),full_page=True)
                    add=page.locator('.create-user summary')
                    assert add.evaluate('e=>getComputedStyle(e).backgroundColor')=='rgb(215, 255, 62)'
                    assert add.evaluate('e=>getComputedStyle(e).color')=='rgb(61, 89, 28)'
                    assert add.locator('svg').count()==0
                    assert add.locator('span').evaluate('e=>getComputedStyle(e).textAlign')=='center'
                    ab=add.bounding_box(); label=add.locator('span').bounding_box()
                    assert abs(ab['x']+ab['width']/2-label['x']-label['width']/2)<1,(ab,label)
                    assert add.bounding_box()['height']>=44
                    add.click()
                    create=page.get_by_role('button',name='Создать ключ')
                    expect(create).to_be_visible(); expect(create).to_be_enabled()
                    assert create.evaluate('e=>getComputedStyle(e).backgroundColor')=='rgb(215, 255, 62)'
                    assert create.evaluate('e=>getComputedStyle(e).color')=='rgb(36, 50, 15)'
                    box=create.bounding_box(); assert box and box['height']>=44 and box['x']>=0 and box['x']+box['width']<=390
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                    assert owner['key'] not in page.content() and guest['key'] not in page.content()
                    guest_card=page.locator('section.user').filter(has_text='Тестовый пользователь')
                    copies=guest_card.locator('.copy-grid button.copy')
                    assert copies.count()==1
                    box=copies.first.bounding_box(); assert box and box['height']>=44
                    owner_card=page.locator('section.user').filter(has_text='Владелец')
                    owner_card.get_by_role('button',name='Копировать ключ').click()
                    expect(owner_card.get_by_text('Ключ скопирован')).to_be_visible()
                    assert page.evaluate('navigator.clipboard.readText()')==bundle(owner['key'])
                    assert owner['key'] not in page.content()
                    guest_card.get_by_role('button',name='Копировать ключ').click()
                    expect(guest_card.get_by_text('Ключ скопирован')).to_be_visible()
                    assert page.evaluate('navigator.clipboard.readText()')==bundle(guest['key'])
                    guest_card.locator('details > summary').first.click()
                    delete=guest_card.get_by_role('button',name='Удалить')
                    block=guest_card.get_by_role('button',name='Заблокировать')
                    rotate=guest_card.get_by_role('button',name='Новый ключ')
                    db,bb,rb=[x.bounding_box() for x in (delete,block,rotate)]
                    assert abs(bb['y']-rb['y'])<2 and db['y']>bb['y'] and db['width']>=bb['width']+rb['width']
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                    page.screenshot(path=str(out/'manager-mobile-dark-expanded.png'),full_page=True)
                    guest_card.locator('details > summary').first.click()
                    page.screenshot(path=str(out/'manager-mobile-dark.png'),full_page=True)
                    long_name=('Новый тестовый пользователь '+('ОченьДлинноеИмя'*5))[:80]
                    page.locator('#create-carrier input[name=name]').fill(long_name)
                    create.click()
                    expect(page.get_by_text('Ключ создан · ссылка скопирована')).to_be_visible(timeout=5000)
                    page.wait_for_url('**/?created=*#access',timeout=8000)
                    created=next(u for u in m.load()['users'] if u['name']==long_name)
                    assert len(m.load()['users'])==3
                    assert page.evaluate('navigator.clipboard.readText()')==bundle(created['key'])
                    card=page.locator('section.user').filter(has_text='Новый тестовый пользователь')
                    check_user_expand(card,390,'manager-expanded-user-390.png')
                    card.get_by_role('button',name='Копировать ключ').click()
                    expect(card.get_by_text('Ключ скопирован')).to_be_visible()
                    assert page.evaluate('navigator.clipboard.readText()')==bundle(created['key'])
                    page.locator('.create-user summary').click()
                    page.locator('#create-carrier input[name=name]').fill('Второй тестовый пользователь')
                    page.get_by_role('button',name='Создать ключ').click()
                    expect(page.get_by_text('Ключ создан · ссылка скопирована')).to_be_visible(timeout=5000)
                    page.wait_for_url('**/?created=*#access',timeout=8000)
                    second=next(u for u in m.load()['users'] if u['name']=='Второй тестовый пользователь')
                    assert page.evaluate('navigator.clipboard.readText()')==bundle(second['key'])
                    second_card=page.locator('section.user').filter(has_text='Второй тестовый пользователь')
                    second_card.get_by_role('button',name='Копировать ключ').click()
                    expect(second_card.get_by_text('Ключ скопирован')).to_be_visible()
                    assert page.evaluate('navigator.clipboard.readText()')==bundle(second['key'])
                    second_card.locator('details > summary').first.click()
                    second_card.get_by_role('button',name='Новый ключ').click()
                    page.wait_for_url('**/#access')
                    rotated=next(u for u in m.load()['users'] if u['id']==second['id'])
                    assert rotated['key']!=second['key'] and second['key'] not in applied
                    second_card.get_by_role('button',name='Копировать ключ').click()
                    expect(second_card.get_by_text('Ключ скопирован')).to_be_visible()
                    assert page.evaluate('navigator.clipboard.readText()')==bundle(rotated['key'])
                    second_card.locator('details > summary').first.click()
                    second_card.get_by_role('button',name='Заблокировать').click()
                    page.wait_for_url('**/#access')
                    expect(second_card.get_by_text('Заблокирован',exact=True)).to_be_visible()
                    assert second_card.locator('.copy-grid button.copy').count()==0 and rotated['key'] not in applied
                    second_card.locator('details > summary').first.click()
                    second_card.get_by_role('button',name='Разблокировать').click()
                    page.wait_for_url('**/#access')
                    expect(second_card.get_by_role('button',name='Копировать ключ')).to_be_visible()
                    assert rotated['key'] in applied
                    second_card.locator('details > summary').first.click()
                    second_card.get_by_role('button',name='Удалить').click()
                    page.wait_for_url('**/#access')
                    expect(second_card).to_have_count(0)
                    assert rotated['key'] not in applied and len(m.load()['users'])==3
                    page.locator('nav a[href="#system"]').click()
                    check_nav(390,'system')
                    assert 28<=page.locator('div[data-screen=system] > section').first.bounding_box()['y']<=44
                    assert page.locator('[data-theme-choice]').count()==0
                    assert page.evaluate('document.documentElement.dataset.theme')=='light'
                    page.locator('nav a[href="#home"]').click()
                    check_home(390)
                    page.screenshot(path=str(out/'manager-home-light.png'),full_page=True)
                    page.locator('nav a[href="#access"]').click()
                    page.screenshot(path=str(out/'manager-access-light.png'),full_page=True)
                    page.locator('.create-user summary').click()
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                    page.screenshot(path=str(out/'manager-mobile-light.png'),full_page=True)
                    page.set_viewport_size({'width':320,'height':800})
                    print('CAPTURE CSS PIXELS',capture_scale(page,320))
                    assert_actions_aligned(320)
                    long_card=page.locator('section.user').filter(has_text='Новый тестовый пользователь')
                    check_user_expand(long_card,320,'manager-expanded-user-320.png')
                    compact=long_card.locator('.copy-grid button.copy')
                    assert compact.count()==1
                    assert page.locator('.user-carrier-row').evaluate_all('xs=>xs.every(e=>e.scrollWidth<=e.clientWidth+1)')
                    box=compact.first.bounding_box(); assert box and box['height']>=44 and box['x']>=0 and box['x']+box['width']<=320
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                    box=page.get_by_role('button',name='Создать ключ').bounding_box(); assert box and box['height']>=44 and box['x']>=0 and box['x']+box['width']<=320
                    page.locator('nav a[href="#home"]').click()
                    check_home(320)
                    check_nav(320,'home')
                    page.locator('nav a[href="#traffic"]').click()
                    check_nav(320,'traffic')
                    check_stats(320)
                    page.evaluate('window.scrollTo(0,0)')
                    page.screenshot(path=str(out/'manager-traffic-mobile.png'),full_page=True)
                    page.locator('nav a[href="#access"]').click()
                    page.set_viewport_size({'width':1024,'height':900})
                    print('CAPTURE CSS PIXELS',capture_scale(page,1024))
                    check_nav(1024,'access')
                    assert_actions_aligned(1024)
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                    long_card=page.locator('section.user').filter(has_text='Новый тестовый пользователь')
                    check_user_expand(long_card,1024,'manager-expanded-user-1024.png')
                    page.screenshot(path=str(out/'manager-desktop-light.png'),full_page=True)
                    # Compare an Android-like mobile viewport at exactly 100% CSS-pixel scale.
                    mobile=browser.new_context(viewport={'width':390,'height':844},device_scale_factor=1,is_mobile=True,has_touch=True,color_scheme='light',http_credentials={'username':'admin','password':'fixture'})
                    phone=mobile.new_page(); phone.goto('http://127.0.0.1:8790/#home')
                    print('MOBILE CAPTURE CSS PIXELS',capture_scale(phone,390))
                    print('MOBILE CAPTURE PLATFORM FONTS',platform_fonts(phone,'#home-payment-text'))
                    phone.screenshot(path=str(out/'manager-home-mobile-100.png'),full_page=True,scale='css')
                    def viewport_gap(tab):
                        return tab.locator('#dock .manager-nav').evaluate("e=>visualViewport.offsetTop+visualViewport.height-e.getBoundingClientRect().bottom")
                    expect(phone.locator('html')).to_have_attribute('data-home-fits','yes')
                    assert phone.evaluate('document.scrollingElement.scrollHeight <= innerHeight+1')
                    home_gap=viewport_gap(phone)
                    dock_glass=phone.locator('#dock .manager-nav').evaluate("e=>({bg:getComputedStyle(e).backgroundColor,blur:getComputedStyle(e).backdropFilter})")
                    assert dock_glass['bg']=='rgba(255, 255, 255, 0.86)' and dock_glass['blur']=='blur(8px)',dock_glass
                    phone.evaluate('window.scrollTo(0,200)')
                    assert phone.evaluate('window.scrollY')<=1
                    assert abs(viewport_gap(phone)-home_gap)<1
                    # Native scroll/overscroll must stay enabled. Desktop CDP cannot show Chrome Android native refresh UI.
                    css=phone.evaluate("""()=>({root:getComputedStyle(document.documentElement).overflowY,body:getComputedStyle(document.body).overflowY,over:getComputedStyle(document.documentElement).overscrollBehaviorY,touch:getComputedStyle(document.querySelector('main')).touchAction})""")
                    assert css['root'] in ('visible','auto','scroll') and css['body'] in ('visible','auto','scroll') and css['over']=='auto',css
                    assert 'pan-y' in css['touch'] and 'pinch-zoom' in css['touch'],css
                    expect(phone.locator('#home-pull-feedback')).to_have_count(0)
                    assert 0<phone.evaluate('document.scrollingElement.scrollHeight-innerHeight')<=1
                    phone.evaluate('scrollTo(0,0)')
                    document_gets=[]; posts=[]; snapshot_requests=[]; gesture_start=time.monotonic()
                    phone.on('request',lambda req: snapshot_requests.append(req.url) if '?view=snapshot' in req.url else None)
                    phone.on('request',lambda req: document_gets.append(req.url) if req.is_navigation_request() and req.method=='GET' and req.url.startswith('http://127.0.0.1:8790/') else None)
                    phone.on('request',lambda req: posts.append(req.method) if req.method=='POST' else None)
                    swipe=mobile.new_cdp_session(phone)
                    def drag(session,x,y,dx,dy,mid=None,delay=.04):
                        session.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[{'x':x,'y':y,'id':1}]})
                        for fraction in (.25,.5,.75,1):
                            session.send('Input.dispatchTouchEvent',{'type':'touchMove','touchPoints':[{'x':x+dx*fraction,'y':y+dy*fraction,'id':1}]})
                            time.sleep(delay)
                            if fraction==.5 and mid: mid()
                        session.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]})
                    def active_screen(name):
                        expect(phone.locator('html')).to_have_attribute('data-active-screen',name)
                        expect(phone.locator('nav a[href="#'+name+'"]')).to_have_attribute('aria-current','location')
                        expect(phone.locator('[data-swipe-preview]')).to_have_count(0)
                        expect(phone.locator("[data-swipe-moving]")).to_have_count(0)
                        assert phone.evaluate("()=>[...document.querySelectorAll('main > div[data-screen]')].every(e=>!e.style.transform&&!e.style.opacity&&!e.style.filter&&!e.hasAttribute('data-swipe-moving'))")
                    def midpoint(name):
                        expect(phone.locator('[data-screen="'+name+'"][data-swipe-preview]')).to_be_visible()
                        rect=phone.locator('[data-screen="'+name+'"]').bounding_box()
                        assert rect['x']<390 and rect['x']+rect['width']>0,rect
                        assert phone.evaluate("getComputedStyle(document.querySelector('[data-swipe-moving]')).transform")!='none'
                        assert abs(viewport_gap(phone)-home_gap)<1
                        assert phone.evaluate('document.scrollingElement.scrollWidth <= innerWidth+1')
                        shade=phone.locator('[data-swipe-preview]').evaluate("""e=>({shadow:getComputedStyle(e).boxShadow,feather:getComputedStyle(e,'::after').backgroundImage,width:getComputedStyle(e,'::after').width,filter:getComputedStyle(e).filter,opacity:Number(getComputedStyle(e).opacity),progress:1-Math.abs(new DOMMatrixReadOnly(getComputedStyle(e).transform).m41)/innerWidth})""")
                        assert shade['shadow']=='none' and shade['width']=='32px' and 'linear-gradient' in shade['feather'] and shade['filter']=='none' and 0<shade['opacity']<1 and abs(shade['opacity']-shade['progress'])<.035,shade
                        origin=phone.locator('html').get_attribute('data-active-screen')
                        phone.screenshot(path=str(out/('manager-swipe-'+origin+'-to-'+name+'.png')),scale='css')
                    # Burst of moves in a single JS task: layout writes wait for one frame and use latest x.
                    burst=phone.evaluate("""()=>{const target=document.elementFromPoint(300,185);function send(type,x){const t=new Touch({identifier:91,target,clientX:x,clientY:185,pageX:x,pageY:185,screenX:x,screenY:185});target.dispatchEvent(new TouchEvent(type,{bubbles:true,cancelable:true,touches:type==="touchend"?[]:[t],changedTouches:[t],targetTouches:type==="touchend"?[]:[t]}))}send("touchstart",300);for(let x=290;x>=150;x-=10)send("touchmove",x);window.fixtureSwipeEnd=()=>send("touchend",150);return {transform:document.querySelector('[data-screen=home]').style.transform,preview:!!document.querySelector('[data-swipe-preview]'),moving:!!document.querySelector('[data-swipe-moving]')}}""")
                    assert not burst['transform'] and not burst['preview'] and burst['moving'],burst
                    expect(phone.locator('[data-screen=access][data-swipe-preview]')).to_be_visible()
                    assert phone.locator('[data-screen=home]').evaluate("e=>new DOMMatrixReadOnly(getComputedStyle(e).transform).m41") <= -149
                    phone.evaluate("()=>{window.fixtureSwipeEnd(); delete window.fixtureSwipeEnd}")
                    active_screen('access')
                    drag(swipe,90,42,150,0); active_screen('home')
                    drag(swipe,180,75,0,125); active_screen('home')
                    assert len(document_gets)==0
                    drag(swipe,380,185,-160,0); active_screen('home')
                    drag(swipe,160,185,150,0); active_screen('home')
                    drag(swipe,300,185,-28,0,delay=.12); active_screen('home')
                    # Blank Home space below last card belongs to the content viewport, not the dock.
                    blanks=phone.evaluate("""()=>{const last=document.querySelector('main > div[data-screen=home]').lastElementChild.getBoundingClientRect(),dock=document.querySelector('#dock .manager-nav').getBoundingClientRect();const y=(last.bottom+dock.top)/2,t=document.elementFromPoint(300,y);return {y,gap:dock.top-last.bottom,target:t?.tagName}}""")
                    assert blanks['gap']>8,blanks
                    drag(swipe,300,blanks['y'],-150,0,lambda:midpoint('access')); active_screen('access')
                    drag(swipe,90,42,150,0); active_screen('home')
                    assert posts==[] and document_gets==[],(posts,document_gets)
                    # Payment surface is a real anchor, not an empty screen. Moving reveals Access before release without navigation.
                    pay=phone.locator('#home-payment').bounding_box()
                    drag(swipe,300,pay['y']+pay['height']/2,-244,0,lambda:midpoint('access')); active_screen('access')
                    drag(swipe,10,42,160,0); active_screen('access')
                    sync=phone.locator('.sync-action button')
                    sync.scroll_into_view_if_needed()
                    r=sync.bounding_box()
                    drag(swipe,300,r['y']+r['height']/2,-150,0,lambda:midpoint('traffic')); active_screen('traffic')
                    assert posts==[],posts
                    drag(swipe,65,42,260,0,lambda:midpoint('access')); active_screen('access')
                    phone.locator('.create-user summary').scroll_into_view_if_needed()
                    r=phone.locator('.create-user summary').bounding_box()
                    drag(swipe,300,r['y']+r['height']/2,-150,0); active_screen('traffic')
                    drag(swipe,90,42,150,0); active_screen('access')
                    expect(phone.locator('.create-user details')).not_to_have_attribute('open','')
                    r=phone.locator('.create-user summary').bounding_box()
                    phone.touchscreen.tap(r['x']+r['width']/2,r['y']+r['height']/2)
                    expect(phone.locator('.create-user details')).to_have_attribute('open','')
                    phone.locator('#create-carrier input[name=name]').focus()
                    drag(swipe,300,42,-150,0); active_screen('access')
                    phone.locator('.create-user summary').click()
                    phone.evaluate('window.scrollTo(0,0)')
                    phone.evaluate("""()=>{const d=document.createElement('dialog');d.id='fixture-dialog';d.textContent='Fixture';document.body.appendChild(d);d.showModal()}""")
                    drag(swipe,300,42,-150,0); active_screen('access')
                    phone.evaluate("""()=>{const d=document.querySelector('#fixture-dialog');d.close();d.remove()}""")
                    drag(swipe,300,42,-150,0); active_screen('traffic')
                    day=phone.locator('[data-chart-day="5"]')
                    day.scroll_into_view_if_needed()
                    db=day.bounding_box()
                    drag(swipe,db['x']+db['width']/2,db['y']+db['height']/2,-110,0); active_screen('system')
                    drag(swipe,90,42,150,0); active_screen('traffic')
                    day.scroll_into_view_if_needed()
                    db=day.bounding_box()
                    phone.touchscreen.tap(db['x']+db['width']/2,db['y']+db['height']/2)
                    expect(day).to_have_attribute('aria-pressed','true')
                    phone.evaluate('window.scrollTo(0,0)')
                    drag(swipe,300,42,-150,0); active_screen('system')
                    drag(swipe,300,42,-150,0); active_screen('system')
                    drag(swipe,90,42,150,0); active_screen('traffic')
                    drag(swipe,90,42,150,0); active_screen('access')
                    drag(swipe,90,42,150,0); active_screen('home')
                    expect(phone.locator('html')).to_have_attribute('data-home-fits','yes')
                    assert len(document_gets)==0 and posts==[],(document_gets,posts)
                    phone.emulate_media(reduced_motion='reduce')
                    def reduced_mid():
                        expect(phone.locator('[data-swipe-preview]')).to_be_visible()
                        assert phone.locator('[data-swipe-preview]').evaluate("e=>getComputedStyle(e).filter==='none'&&getComputedStyle(e).opacity==='1'")
                    drag(swipe,300,185,-150,0,reduced_mid); active_screen('access')
                    drag(swipe,90,42,150,0,reduced_mid); active_screen('home')
                    phone.emulate_media(reduced_motion='no-preference')
                    swipe.send('Emulation.setPageScaleFactor',{'pageScaleFactor':1.5})
                    phone.wait_for_function('visualViewport.scale>1.1')
                    expect(phone.locator('html')).not_to_have_attribute('data-home-fits','yes')
                    drag(swipe,180,250,0,-100); active_screen('home')
                    swipe.send('Emulation.setPageScaleFactor',{'pageScaleFactor':1})
                    phone.wait_for_function('visualViewport.scale===1')
                    expect(phone.locator('html')).to_have_attribute('data-home-fits','yes')
                    swipe.detach()
                    print('NATIVE ROOT OVERSCROLL / INTERACTIVE TOUCH SWIPE, SNAPBACK, BUTTON NO POST, GRAPH TAP, ZOOM PASS')
                    # Chrome's optional CDP safe-area override exercises the invariant maximum padding.
                    safe=mobile.new_cdp_session(phone)
                    try:
                        safe.send('Emulation.setSafeAreaInsetsOverride',{'insets':{'bottom':24,'bottomMax':24,'top':0,'topMax':0,'left':0,'leftMax':0,'right':0,'rightMax':0}})
                    except Exception as exc:
                        print('CDP SAFE AREA OVERRIDE UNAVAILABLE',type(exc).__name__)
                    else:
                        phone.wait_for_function("parseFloat(getComputedStyle(document.querySelector('#dock')).paddingBottom)===36")
                        full_pad=phone.locator('#dock').evaluate('e=>getComputedStyle(e).paddingBottom')
                        full_gap=viewport_gap(phone)
                        assert abs(full_gap-36)<1
                        safe.send('Emulation.setSafeAreaInsetsOverride',{'insets':{'bottom':0,'bottomMax':24,'top':0,'topMax':0,'left':0,'leftMax':0,'right':0,'rightMax':0}})
                        phone.wait_for_function("parseFloat(getComputedStyle(document.querySelector('#dock')).bottom)===-24")
                        assert phone.locator('#dock').evaluate('e=>getComputedStyle(e).paddingBottom')==full_pad
                        assert abs(viewport_gap(phone)-12)<1
                        safe.send('Emulation.setSafeAreaInsetsOverride',{'insets':{'bottom':0,'bottomMax':0,'top':0,'topMax':0,'left':0,'leftMax':0,'right':0,'rightMax':0}})
                        print('CDP SAFE AREA MAX PADDING PASS')
                    safe.detach()
                    phone.set_viewport_size({'width':320,'height':400})
                    expect(phone.locator('html')).to_have_attribute('data-home-fits','no')
                    assert phone.evaluate('document.scrollingElement.scrollHeight > innerHeight')
                    short_gap=viewport_gap(phone)
                    short_touch=mobile.new_cdp_session(phone)
                    drag(short_touch,170,290,0,-160)
                    phone.wait_for_function('window.scrollY>0',timeout=5000)
                    active_screen('home')
                    assert len(document_gets)==0,document_gets
                    expect(phone.locator('#home-pull-feedback')).to_have_count(0)
                    short_touch.detach()
                    phone.evaluate('window.scrollTo(0,document.scrollingElement.scrollHeight)')
                    assert phone.evaluate('window.scrollY')>0
                    assert abs(viewport_gap(phone)-short_gap)<1
                    assert phone.locator('.home-traffic').bounding_box()['y']+phone.locator('.home-traffic').bounding_box()['height']<=phone.locator('#dock .manager-nav').bounding_box()['y']+1
                    phone.set_viewport_size({'width':390,'height':844})
                    expect(phone.locator('html')).to_have_attribute('data-home-fits','yes')
                    assert phone.evaluate('window.scrollY')<=1

                    phone.locator('nav a[href="#access"]').click()
                    expect(phone.locator('html')).not_to_have_attribute('data-home-fits','yes')
                    expect(phone.locator('nav a[href="#access"]')).to_have_attribute('aria-current','location',timeout=5000)
                    print('POST RESIZE CAPTURE',capture_scale(phone,390))
                    for _ in range(50):
                        geometry=phone.evaluate("""()=>{const a=document.querySelector('nav a[aria-current]'),p=document.querySelector('.nav-selection'),d=document.querySelector('#dock .manager-nav');const x=a.getBoundingClientRect(),y=p.getBoundingClientRect(),z=d.getBoundingClientRect();return {screen:document.documentElement.dataset.activeScreen,href:a.getAttribute('href'),active:[x.x,x.width],pill:[y.x,y.width],dock:[z.x,z.width],transform:getComputedStyle(p).transform,viewport:innerWidth,scale:visualViewport.scale}}""")
                        if abs(geometry['active'][0]+geometry['active'][1]/2-geometry['pill'][0]-geometry['pill'][1]/2)<2: break
                        time.sleep(.03)
                    else: raise AssertionError(('mobile dock selection after resize',geometry))
                    phone.screenshot(path=str(out/'manager-access-mobile-100.png'),full_page=True,scale='css')
                    phone.set_viewport_size({'width':390,'height':600})
                    assert phone.evaluate('document.scrollingElement.scrollHeight > innerHeight')
                    access_gap=viewport_gap(phone)
                    phone.evaluate('window.scrollTo(0,document.scrollingElement.scrollHeight)')
                    assert phone.evaluate('window.scrollY')>0
                    assert abs(viewport_gap(phone)-access_gap)<1
                    assert len(snapshot_requests)<=int((time.monotonic()-gesture_start+5)//60),(snapshot_requests,time.monotonic()-gesture_start)
                    before_snapshot=len(snapshot_requests);before_doc=len(document_gets)
                    phone.reload(wait_until='domcontentloaded')
                    for _ in range(50):
                        if len(snapshot_requests)>before_snapshot: break
                        phone.wait_for_timeout(50)
                    assert len(document_gets)==before_doc+1 and len(snapshot_requests)>before_snapshot,(document_gets,snapshot_requests)
                    print('FRAME COALESCING / TAB REQUEST CADENCE / NATIVE RELOAD FRESH SNAPSHOT PASS')
                    print('HOME FIT/SHORT SCROLL AND ACCESS FIXED DOCK PASS')
                    mobile.close()
                    context.close(); browser.close()
            finally: srv.shutdown(); srv.server_close()
        print('MANAGER REAL CHROMIUM CREATE/COPY, 320/390/1024 LAYOUT PASS')
if __name__=='__main__': main()
