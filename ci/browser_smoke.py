import pathlib, re, subprocess, sys, tempfile, time
from playwright.sync_api import sync_playwright, expect
app=pathlib.Path(sys.argv[1]).resolve()
binary=app/"Contents/MacOS/SalesFlow"
with tempfile.TemporaryDirectory(prefix="sales-flow-browser-") as tmp:
    p=subprocess.Popen([str(binary),"--no-browser","--data-dir="+tmp],stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    try:
        marker=pathlib.Path(tmp)/"v3-url"
        for _ in range(100):
            if marker.is_file(): break
            if p.poll() is not None: raise RuntimeError("application stopped")
            time.sleep(.2)
        else: raise RuntimeError("application did not start")
        url=marker.read_text().strip()
        assert re.fullmatch(r"http://127\.0\.0\.1:\d+/",url)
        with sync_playwright() as pw:
            for engine in [pw.chromium,pw.webkit]:
                browser=engine.launch()
                context=browser.new_context(viewport={"width":1280,"height":900})
                page=context.new_page()
                errors=[]
                page.on("pageerror",lambda err: errors.append(str(err)))
                # No browser navigation to paid providers or external networks.
                page.route("**/*",lambda route: route.continue_() if route.request.url.startswith(url) else route.abort())
                page.goto(url)
                expect(page.locator("#provider-switches input[data-provider=shikari]")).to_be_visible()
                expect(page.locator("#provider-catalog a[href='https://t.me/KlientScan_bot']")).to_be_visible()
                expect(page.locator("#provider-catalog a[href='https://shikari.do/api-access/docs']")).to_be_visible()
                page.locator("#profile").fill("@Browser_Test")
                page.locator("#save-profile").click()
                expect(page.locator("#profile-label")).to_contain_text("@Browser_Test")
                page.reload()
                expect(page.locator("#profile")).to_have_value("@Browser_Test")
                page.locator("#demo").click()
                expect(page.locator("#status")).to_contain_text("дублей:")
                expect(page.locator("#draft")).to_have_text("1")
                expect(page.locator("#review")).to_have_text("1")
                expect(page.locator("#leads article")).to_have_count(2)
                assert page.locator("#leads a").count()==0
                page.locator("#filter").select_option("filtered")
                expect(page.locator("#leads article")).to_have_count(2)
                expect(page.locator("#leads article").first).to_contain_text("Отсеяно")
                page.locator("#filter").select_option("all")
                expect(page.locator("#leads article")).to_have_count(2)
                expect(page.locator("#leads article").first).to_contain_text("Требует проверки")
                toggle=page.locator("[data-provider=shikari]")
                toggle.uncheck()
                expect(page.locator("#live")).to_be_disabled()
                page.reload()
                expect(page.locator("[data-provider=shikari]")).not_to_be_checked()
                expect(page.locator("#live")).to_be_disabled()
                page.locator("[data-provider=shikari]").check()
                expect(page.locator("#live")).to_be_enabled()
                page.locator("[data-provider=telegram]").uncheck()
                expect(page.locator("#intake-pull")).to_be_disabled()
                page.locator("[data-provider=telegram]").check()
                expect(page.locator("#intake-pull")).to_be_enabled()
                page.locator("#manual-provider").select_option("lidopad")
                page.locator("#manual-text").fill("Нужен дизайнер сайта на Tilda")
                page.locator("#manual-link").fill("https://kwork.ru/project/123")
                page.locator("#direct-confirmed").check()
                page.locator("#manual-add").click()
                expect(page.locator("#manual-status")).to_contain_text("Биржи исключены")
                expect(page.locator("#direct-confirmed")).not_to_be_checked()
                page.locator("#manual-link").fill("https://t.me/example_user/42")
                page.locator("#manual-add").click()
                expect(page.locator("#manual-status")).to_contain_text("Новых:")
                expect(page.locator("#mode")).to_have_value("live")
                expect(page.locator("#leads a")).to_have_count(1)
                page.locator("#src-url").fill("@browser_test")
                page.locator("#src-add").click()
                expect(page.locator("#src-list")).to_contain_text("browser_test")
                page.reload()
                expect(page.locator("#src-list")).to_contain_text("browser_test")
                page.locator("#src-list button").filter(has_text="Удалить").click()
                expect(page.locator("#src-list")).not_to_contain_text("browser_test")
                for width in (360,390,768,1280):
                    page.set_viewport_size({"width":width,"height":900})
                    for scheme in ("light","dark"):
                        page.emulate_media(color_scheme=scheme)
                        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"),(width,scheme)
                        assert page.locator("#demo").evaluate("(el)=>getComputedStyle(el).color")=="rgb(255, 255, 255)"
                assert not errors,errors
                print(f"{engine.name}: real browser UI, filters, import, persistence, links, responsive layout, light/dark: OK")
                context.close()
                browser.close()
    finally:
        p.terminate()
        try: p.wait(timeout=5)
        except subprocess.TimeoutExpired: p.kill();p.wait()
