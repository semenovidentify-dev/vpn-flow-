"""Fresh CI machine only. Exercise the installed service UI from Edge/Chrome."""
import asyncio
import os
from pathlib import Path
import sys
from playwright.async_api import async_playwright
from control import ticket

async def main():
    if os.environ.get('GITHUB_ACTIONS') != 'true':
        raise RuntimeError('CI smoke test only')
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
            assert '0.1.4' in await page.locator('#place').inner_text()
            Path('previews-installed').mkdir(exist_ok=True)
            await page.screenshot(path='previews-installed/installed-setup.png',full_page=True)
            assert not errors, errors
            print('Installed browser: first run, version and refresh OK')
        finally:
            await browser.close()

if __name__=='__main__':
    asyncio.run(main())
