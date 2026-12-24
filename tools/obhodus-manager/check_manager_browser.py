#!/usr/bin/env python3
"""Real Chromium at phone and desktop widths using the actual Manager HTTP handler.
Synthetic credentials and mocked service acknowledgements only; no live VPN.
"""
import json, tempfile, threading, time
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
            m.save({'prefix':'olcrtc://mtslink?vp8channel@https://my.mts-link.ru/j/123/456#','suffix':'','users':[owner,guest]})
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
                    create=page.get_by_role('button',name='Создать ключ')
                    expect(create).to_be_visible(); expect(create).to_be_enabled()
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
                    page.locator('#create-carrier input[name=name]').fill('Новый тестовый пользователь')
                    create.click()
                    expect(page.get_by_text('Ключ создан · ссылка скопирована')).to_be_visible(timeout=5000)
                    page.wait_for_url('**/?created=*#access',timeout=8000)
                    created=next(u for u in m.load()['users'] if u['name']=='Новый тестовый пользователь')
                    assert len(m.load()['users'])==3
                    assert page.evaluate('navigator.clipboard.readText()')==bundle(created['key'])
                    card=page.locator('section.user').filter(has_text='Новый тестовый пользователь')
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
                    page.locator('[data-theme-choice=light]').click()
                    page.locator('nav a[href="#access"]').click()
                    page.locator('.create-user summary').click()
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                    page.screenshot(path=str(out/'manager-mobile-light.png'),full_page=True)
                    page.set_viewport_size({'width':320,'height':800})
                    compact=page.locator('section.user').filter(has_text='Новый тестовый пользователь').locator('.copy-grid button.copy')
                    assert compact.count()==1
                    box=compact.first.bounding_box(); assert box and box['height']>=44 and box['x']>=0 and box['x']+box['width']<=320
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                    box=page.get_by_role('button',name='Создать ключ').bounding_box(); assert box and box['height']>=44 and box['x']>=0 and box['x']+box['width']<=320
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
