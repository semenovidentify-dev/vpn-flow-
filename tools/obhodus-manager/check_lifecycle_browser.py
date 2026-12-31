from check_awg_browser import m, main, key, PROFILE, Path, expect
def flow(page,ctx,env):
    fake=env["fake"];reg=m.paired_registry();reserve=env["reserve"];out=env['out']
    old='1.3.32' in m.__doc__
    mark="before" if old else "after"
    # Browser fixture users, always synthetic
    reserve.update(sync=True,proof_link='up')
    env["awgobj"].template(PROFILE)
    page.set_default_timeout(4500)
    page.goto('http://127.0.0.1:8790/#access')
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
    reserve['sync']=None
    card.locator('.pair-more summary').first.click()
    if old:page.once('dialog',lambda dialog:dialog.accept())
    card.locator('.pair-delete-user').click()
    if not old:
        page.screenshot(path=str(out/'after-confirm-390.png'))
        page.locator('#confirm-remove').click()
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
    assert not env['errors'],env['errors']

if __name__=="__main__":main(flow)
