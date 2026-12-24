#!/usr/bin/env python3
"""Real Chromium at phone and desktop widths using the actual Manager HTTP handler.
Synthetic credentials and mocked service acknowledgements only; no live VPN.
"""
import json, tempfile, threading, time
from pathlib import Path
from unittest.mock import patch
from playwright.sync_api import sync_playwright, expect
import manager as m

def main():
    with tempfile.TemporaryDirectory() as d:
        state=Path(d); room=state/'ktalk.room'
        room.write_text('https://fixture.ktalk.ru/test-room'); room.chmod(0o600)
        owner={'id':'1'*32,'name':'Владелец','key':'a'*64,'owner':True,'active':True}
        guest={'id':'2'*32,'name':'Тестовый пользователь','key':'b'*64,'owner':False,'active':True}
        ident={'pid':'123','invocation':'a'*32}
        stats={'link':'up','keys':{},'total':{'up':0,'down':0},'sessions':{}}
        reserve={'configured':True,'running':True,'stats':{**stats,'sessions':{m.key_id(guest['key']):1}},'sync':True}
        out=Path('browser-evidence'); out.mkdir(exist_ok=True)
        applied={owner['key'],guest['key']}
        def ack(*args):
            nonlocal applied
            keys={u['key'] for u in m.load()['users'] if u['active']}
            count=len(keys); added=len(keys-applied); removed=len(applied-keys)
            applied=keys
            return [{'_PID':'123','_SYSTEMD_INVOCATION_ID':'a'*32,'MESSAGE':f'key ring reloaded: {count} keys (added {added}, removed {removed}), closed {removed} peers'}]
        with patch.object(m,'STATE',state),patch.object(m,'RING',state/'keys.txt'),patch.object(m,'KTALK_ROOM',room),patch.object(m,'ready',return_value=True),patch.object(m,'identity',return_value=ident),patch.object(m,'checkpoint',return_value={**ident,'cursor':'test'}),patch.object(m,'active',return_value=True),patch.object(m,'cmd',return_value=type('R',(),{'returncode':0})()),patch.object(m,'journal_entries',side_effect=ack),patch.object(m,'diagnostic',return_value={'vpn_active':True,'old_manager_active':False}),patch.object(m,'read_stats',return_value=stats),patch.object(m,'reserve_snapshot',return_value=reserve),patch.object(m,'installed_revision',return_value=''):
            m.save({'prefix':'olcrtc://mtslink?vp8channel@fixture#','suffix':'','users':[owner,guest]})
            m.atomic(state/'apply.json',json.dumps({'status':'confirmed','digest':m.ring_digest(),'identity':ident,'result':{'count':2,'closed':0}}))
            m.publish_snapshot(stats,{},reserve=reserve)
            srv=m.ThreadingHTTPServer(('127.0.0.1',8790),m.Handler); srv.password='fixture'; srv.csrf='test'
            threading.Thread(target=srv.serve_forever,daemon=True).start()
            try:
                with sync_playwright() as p:
                    browser=p.chromium.launch(headless=True)
                    context=browser.new_context(viewport={'width':390,'height':844},device_scale_factor=1,color_scheme='dark',http_credentials={'username':'admin','password':'fixture'},permissions=['clipboard-read','clipboard-write'])
                    page=context.new_page()
                    page.on('dialog',lambda dialog:dialog.accept())
                    page.goto('http://127.0.0.1:8790/#access')
                    page.locator('.create-user summary').click()
                    mts=page.get_by_role('button',name='Создать ключ МТС Линк')
                    ktalk=page.get_by_role('button',name='Создать ключ Контур.Толк')
                    expect(mts).to_be_visible(); expect(ktalk).to_be_visible(); expect(ktalk).to_be_enabled()
                    for button in (mts,ktalk):
                        box=button.bounding_box(); assert box and box['height']>=44 and box['x']>=0 and box['x']+box['width']<=390
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                    guest_card=page.locator('section.user').filter(has_text='Тестовый пользователь')
                    copies=guest_card.locator('.copy-grid button.copy')
                    assert copies.count()==2
                    left,right=[copies.nth(i).bounding_box() for i in (0,1)]
                    assert abs(left['y']-right['y'])<2 and left['x']<right['x'] and min(left['height'],right['height'])>=44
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
                    page.locator('#create-carrier input[name=name]').fill('Новый тестовый пользователь')
                    ktalk.click()
                    expect(page.get_by_text('Ключ создан · ссылка скопирована')).to_be_visible(timeout=5000)
                    page.wait_for_url('**/?created=*#access',timeout=8000)
                    created=next(u for u in m.load()['users'] if u['name']=='Новый тестовый пользователь')
                    assert len(m.load()['users'])==3
                    assert page.evaluate('navigator.clipboard.readText()')=='olcrtc://ktalk?datachannel@https://fixture.ktalk.ru/test-room#'+created['key']+'$LTE-KTalk-Permanent'
                    card=page.locator('section.user').filter(has_text='Новый тестовый пользователь')
                    card.get_by_role('button',name='Копировать ссылку МТС Линк').click()
                    expect(card.get_by_text('Ссылка скопирована')).to_be_visible()
                    assert page.evaluate('navigator.clipboard.readText()')=='olcrtc://mtslink?vp8channel@fixture#'+created['key']+'$LTE-MTS-Permanent'
                    # Exercise both provider-specific creation actions through actual HTTP.
                    page.locator('.create-user summary').click()
                    page.locator('#create-carrier input[name=name]').fill('МТС тестовый пользователь')
                    page.get_by_role('button',name='Создать ключ МТС Линк').click()
                    expect(page.get_by_text('Ключ создан · ссылка скопирована')).to_be_visible(timeout=5000)
                    page.wait_for_url('**/?created=*#access',timeout=8000)
                    second=next(u for u in m.load()['users'] if u['name']=='МТС тестовый пользователь')
                    assert page.evaluate('navigator.clipboard.readText()')=='olcrtc://mtslink?vp8channel@fixture#'+second['key']+'$LTE-MTS-Permanent'
                    second_card=page.locator('section.user').filter(has_text='МТС тестовый пользователь')
                    second_card.get_by_role('button',name='Копировать ссылку Контур.Толк').click()
                    expect(second_card.get_by_text('Ссылка скопирована')).to_be_visible()
                    assert page.evaluate('navigator.clipboard.readText()')=='olcrtc://ktalk?datachannel@https://fixture.ktalk.ru/test-room#'+second['key']+'$LTE-KTalk-Permanent'
                    second_card.locator('details > summary').first.click()
                    second_card.get_by_role('button',name='Новый ключ').click()
                    page.wait_for_url('**/#access')
                    rotated=next(u for u in m.load()['users'] if u['id']==second['id'])
                    assert rotated['key']!=second['key'] and second['key'] not in applied
                    second_card.get_by_role('button',name='Копировать ссылку Контур.Толк').click()
                    expect(second_card.get_by_text('Ссылка скопирована')).to_be_visible()
                    assert page.evaluate('navigator.clipboard.readText()')=='olcrtc://ktalk?datachannel@https://fixture.ktalk.ru/test-room#'+rotated['key']+'$LTE-KTalk-Permanent'
                    second_card.locator('details > summary').first.click()
                    second_card.get_by_role('button',name='Заблокировать').click()
                    page.wait_for_url('**/#access')
                    expect(second_card.get_by_text('Заблокирован',exact=True)).to_be_visible()
                    assert second_card.locator('.copy-grid button.copy').count()==0 and rotated['key'] not in applied
                    second_card.locator('details > summary').first.click()
                    second_card.get_by_role('button',name='Разблокировать').click()
                    page.wait_for_url('**/#access')
                    expect(second_card.get_by_role('button',name='Копировать ссылку МТС Линк')).to_be_visible()
                    assert rotated['key'] in applied
                    second_card.locator('details > summary').first.click()
                    second_card.get_by_role('button',name='Удалить').click()
                    page.wait_for_url('**/#access')
                    expect(second_card).to_have_count(0)
                    assert rotated['key'] not in applied and len(m.load()['users'])==3
                    page.locator('nav a[href="#system"]').click()
                    page.locator('[data-theme-choice=light]').click()
                    page.locator('nav a[href="#access"]').click()
                    page.locator('.create-user summary').click()
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                    page.screenshot(path=str(out/'manager-mobile-light.png'),full_page=True)
                    page.set_viewport_size({'width':320,'height':800})
                    compact=page.locator('section.user').filter(has_text='Новый тестовый пользователь').locator('.copy-grid button.copy')
                    l,r=[compact.nth(i).bounding_box() for i in (0,1)]
                    assert abs(l['y']-r['y'])<2 and l['height']>=44 and r['height']>=44
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                    a,b=[page.get_by_role('button',name=n).bounding_box() for n in ('Создать ключ МТС Линк','Создать ключ Контур.Толк')]
                    assert abs(a['y']-b['y'])<2 and abs(a['width']-b['width'])<2 and abs(a['height']-b['height'])<2
                    for button in (page.get_by_role('button',name='Создать ключ МТС Линк'),page.get_by_role('button',name='Создать ключ Контур.Толк')):
                        box=button.bounding_box(); assert box and box['height']>=44 and box['x']>=0 and box['x']+box['width']<=320
                    page.locator('nav a[href="#traffic"]').click()
                    expect(page.get_by_text('История · Контур.Толк')).to_be_visible()
                    expect(page.get_by_text('История · МТС Линк')).to_be_visible()
                    page.screenshot(path=str(out/'manager-traffic-mobile.png'),full_page=True)
                    page.locator('nav a[href="#access"]').click()
                    page.set_viewport_size({'width':1024,'height':900})
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                    page.screenshot(path=str(out/'manager-desktop-light.png'),full_page=True)
                    context.close(); browser.close()
            finally: srv.shutdown(); srv.server_close()
        print('MANAGER REAL CHROMIUM CREATE/COPY, 320/390/1024 LAYOUT PASS')
if __name__=='__main__': main()
