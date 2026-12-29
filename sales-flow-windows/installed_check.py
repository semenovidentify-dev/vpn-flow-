"""Fresh CI machine only. Exercise the installed service UI from Edge/Chrome."""
import asyncio
import os
from pathlib import Path
import sys
from playwright.async_api import async_playwright
from control import ticket
import http.client

def packaged_mini():
    def request(method,path,body=None):
        con=http.client.HTTPConnection('127.0.0.1',47825,timeout=5)
        try:
            con.request(method,path,body=body,headers={'Content-Type':'application/json'})
            response=con.getresponse()
            assert response.headers.get('Access-Control-Allow-Origin') is None
            return response.status,response.read()
        finally:
            con.close()
    code,html=request('GET','/')
    assert code==200 and b'data-mode="mini"' in html and b'telegram-web-app.js' in html
    for name in ['app.mjs','business.mjs','flow.mjs','works.mjs','workview.mjs','contacts.mjs','data.mjs','motion.mjs','rules.mjs','style.css',
                 'ui.mjs','icon.svg']:
        code,blob=request('GET','/'+name)
        assert code==200 and blob and b'anna_demo' not in blob
        assert blob==(Path(__file__).parent/'ui'/'mini'/name).read_bytes(),name
    assert request('POST','/api/auth',b'{}')[0]==401
    for path in ('orders','journal','mark','preview','dashboard','item','run','source','membership','outbox','works','works/part'):
        assert request('POST','/api/'+path,b'{}')[0]==401
    print('Installed Mini App matches bundled v4 files, no anonymous access.')

async def main():
    if os.environ.get('GITHUB_ACTIONS') != 'true':
        raise RuntimeError('CI smoke test only')
    packaged_mini()
    root = Path(os.environ['ProgramFiles']) / 'SalesFlowPC'
    chrome = Path(os.environ['ProgramFiles']) / 'Google/Chrome/Application/chrome.exe'
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(channel='chrome' if chrome.exists() else 'msedge')
        page = await browser.new_page(viewport={'width':1366,'height':768})
        try:
            errors=[]
            page.on('pageerror',lambda e: errors.append(type(e).__name__))
            # Never include the one-time launch URL in the job log.
            try:
                await page.goto('http://127.0.0.1:47824/#'+ticket((root/'Control'/'entry.key').read_bytes()))
            except Exception:
                raise RuntimeError('Installed panel did not open') from None
            await page.wait_for_selector('input[name=id]',timeout=8000)
            assert '#' not in page.url
            await page.reload()
            await page.wait_for_selector('input[name=hash]',timeout=8000)
            await page.locator('#help>summary').click()
            assert '0.1.11' in await page.locator('#place').inner_text()
            await page.locator('#help>summary').click()
            Path('previews-installed').mkdir(exist_ok=True)
            await page.screenshot(path='previews-installed/installed-setup.png',full_page=True)
            assert not errors, errors
            print('Installed browser: first run, version and refresh OK')
        finally:
            await browser.close()

if __name__=='__main__':
    asyncio.run(main())
