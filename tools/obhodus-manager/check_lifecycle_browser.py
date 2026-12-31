from check_awg_browser import m, main, key, PROFILE, Path, expect
def flow(page,ctx,env):
    fake=env["fake"];reg=m.paired_registry();reserve=env["reserve"];out=env['out']
    old='1.3.32' in m.__doc__
    mark="before" if old else "after"
    # Browser fixture users, always synthetic
    reserve.update(sync=True,proof_link='up')
    env["awgobj"].template(PROFILE)
    page.set_default_timeout(4500)
    page.goto('http://127.0.0.1:8790/'+('#access' if old else ''))
    expect(page.locator('#pair-list')).not_to_be_empty()
    def create(name,mode='both',i=16):
        fake.new_private=key(i);fake.new_public=key(i+1)
        page.locator('#pair-open').click()
        f=page.locator('#pair-form')
        f.locator('input[name=name]').fill(name)
        f.locator(f'input[value={mode}]').check()
        f.locator('button[type=submit]').click()
        card=page.locator('#pair-list .pair-card').filter(has_text=name)
        expect(card).to_be_visible()
        return card
    card=create("Анна")
    uid=card.get_attribute("data-uid")
    create("Планшет","wifi",20);create("Артём","lte",24)
    def shoot(id,width):
        page.evaluate('window.scrollTo({top:0,behavior:"instant"})');page.wait_for_timeout(360)
        page.screenshot(path=str(out/f'{mark}-{id}-{width}.png'))
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(id,width)
    for width,height in [(320,700),(390,844),(430,932),(1440,940)]:
        page.set_viewport_size(dict(width=width,height=height))
        for screen in ['home','traffic','system','awg','access']:
            page.locator(f'nav a[href="#{screen}"]').click()
            if screen=='access': expect(card).to_be_visible()
            shoot(screen,width)
        page.locator("#pair-open").click();shoot("create",width);page.locator("#pair-cancel").click()
    page.set_viewport_size(dict(width=390,height=844))
    if not old:
        import io,base64,zxingcpp
        from PIL import Image
        uri=reg.unified(uid)
        other={u:reg.unified(u) for u in m.paired_access.records(m.STATE) if u!=uid}
        card.locator('.pair-key-actions .pair-primary').click()
        expect(page.locator('#pair-feedback')).to_contain_text('Ключ скопирован')
        assert page.evaluate('navigator.clipboard.readText()')==uri
        with page.expect_response(lambda r:r.request.method=='POST' and 'action=pair_qr' in (r.request.post_data or '')) as qr:
            card.locator('.pair-key-actions .pair-qr-btn').click()
        expect(page.locator('#pair-qr-image')).to_be_visible()
        assert qr.value.status==200 and qr.value.headers['content-type']=='image/png'
        assert qr.value.headers['cache-control']=='no-store'
        # Decode the exact image shown by Chromium, without writing the secret to disk.
        payload=page.locator('#pair-qr-image').evaluate('''async img=>{
          await img.decode();const c=document.createElement("canvas");
          c.width=img.naturalWidth;c.height=img.naturalHeight;
          c.getContext("2d").drawImage(img,0,0);return c.toDataURL().split(",")[1]}''')
        assert zxingcpp.read_barcode(Image.open(io.BytesIO(base64.b64decode(payload)))).bytes==uri.encode()
        print('Key clipboard and visible QR match',flush=True)
        page.locator('#pair-close').click()
        assert page.locator('#pair-secret').input_value()=='' and not page.locator('#pair-qr-image').get_attribute('src')
        card.locator('.pair-more summary').click()
        for idx,remaining in [(0,'wifi'),(1,'lte')]:
            side=card.locator('.pair-line').nth(idx)
            page.once('dialog',lambda dialog:dialog.accept())
            side.get_by_role('button',name='Блокировать',exact=True).click()
            expect(side).to_contain_text("Заблокирован")
            assert reg.unified(uid,remaining).startswith('obhodus://import/v1/')
            side.get_by_role('button',name='Разблокировать',exact=True).click()
            expect(side.get_by_role('button',name='Блокировать',exact=True)).to_be_visible()
            assert reg.unified(uid)==uri
        card.locator('.pair-delete-user').click()
        page.locator('#confirm-cancel').click()
        expect(card.locator('.pair-delete-user')).to_be_enabled()
        assert reg.unified(uid)==uri
        card.locator('.pair-more summary').click()
    reserve['sync']=None
    card.locator('.pair-more summary').first.click()
    if old:page.once('dialog',lambda dialog:dialog.accept())
    card.locator('.pair-delete-user').click()
    if not old:
        page.screenshot(path=str(out/'after-confirm-390.png'))
        with page.expect_response(lambda r:r.request.method=='POST' and 'action=pair_delete' in (r.request.post_data or '')) as op:
            page.locator('#confirm-remove').click()
        assert op.value.status==202 and not op.value.json()['ok']
    if old:
        expect(card).to_have_count(0)
        print("1.3.32",page.locator("#pair-feedback").inner_text())
        print("In registry:",uid in m.paired_access.records(m.STATE),"receipt:",m.paired_access.deletions(m.STATE)[uid],"Wi-Fi:",env['awgobj'].has_client(uid),"MTS:",reg.lte.has(uid))
        page.reload();expect(page.locator('#pair-list')).not_to_be_empty();expect(card).to_have_count(0)
        print("Card after reload",card.count())
        shoot("unverified",390)
    else:
        expect(card.locator('.pair-delete-user')).to_have_text('Повторить удаление')
        shoot('unverified',390)
        page.reload();expect(card).to_contain_text('Толк · нет подтверждения')
        assert not env['awgobj'].has_client(uid) and not reg.lte.has(uid)
        reserve['sync']=True
        card.locator('.pair-delete-user').click();page.locator('#confirm-remove').click()
        expect(card).to_have_count(0)
        assert uid not in m.paired_access.records(m.STATE)
        new=create('Анна',i=38).get_attribute('data-uid')
        assert new!=uid and reg.unified(new)!=uri
        before=reg.unified(new)
        assert reg.delete(uid)['archived'] and reg.unified(new)==before
        assert all(reg.unified(u)==v for u,v in other.items())
        assert all(any(u['id']==env[n]['id'] and u['key']==env[n]['key'] and u['active'] for u in m.load()['users']) for n in ('guest','owner'))
        assert uri not in page.content()
        print('Lifecycle / clipboard / decoded PNG / both block cycles / cancel / pending / reload / retry / same name / replay / isolation PASS')
        health=Path('deploy_awg_manager.sh').read_text().split("python3 - <<'PY'")[-1].split('\nPY\n')[0]
        m.atomic(m.STATE/'password',env['srv'].password)
        exec(compile(health.replace('/var/lib/obhodus-manager/password',str(m.STATE/'password')),'install-health','exec'),{})
        print('Authenticated install health via real HTTP PASS')
    assert not env['errors'],env['errors']

if __name__=="__main__":main(flow)
