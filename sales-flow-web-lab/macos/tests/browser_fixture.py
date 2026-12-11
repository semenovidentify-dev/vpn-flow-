"""Run the actual generated Swift JavaScript on a synthetic browser page only."""
import asyncio,sys
from pathlib import Path
from playwright.async_api import async_playwright
async def main():
    js=Path(sys.argv[1]).read_text()
    marker="SFTEST-"+"a"*24
    cases=[
        ("<div>unrelated</div>",False),
        ("<div style='display:none'>"+marker+"</div>",False),
        ("<div style='opacity:0'><span>"+marker+"</span></div>",False),
        ("<div contenteditable='true'>"+marker+"</div>",False),
        ("<div aria-hidden='true'>"+marker+"</div>",False),
        ("<div style='position:absolute;top:9999px'>"+marker+"</div>",False),
        ("<div>"+marker+" suffix</div>",False),
        ("<div>"+marker+"</div>",True),
    ]
    async with async_playwright() as pw:
        browser=await pw.chromium.launch()
        try:
            page=await browser.new_page()
            for body,expected in cases:
                await page.set_content("<main id='column-center'>"+body+"</main>")
                result=await page.evaluate(js)
                assert result is expected,(body,result,expected)
        finally:await browser.close()
    print("PASS: eight synthetic Chromium fixtures; real Telegram and WebKit not tested")
if __name__=="__main__":asyncio.run(main())
