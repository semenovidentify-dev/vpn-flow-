"""Synthetic browser benchmark only; no Telegram account or data."""
import asyncio,json,math
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as pw:
        browser=await pw.chromium.launch()
        try:
            page=await browser.new_page()
            await page.set_content("<main id='feed'></main>")
            xs=await page.evaluate("""async () => {
                const feed=document.querySelector('#feed'), values=[];
                const observer=new MutationObserver(records=>{
                    for(const r of records) for(const n of r.addedNodes)
                        values.push(performance.now()-Number(n.dataset.started));
                });
                observer.observe(feed,{childList:true});
                for(let i=0;i<200;i++){
                    const el=document.createElement('article');
                    el.dataset.started=String(performance.now());
                    el.textContent='Synthetic job '+i;
                    feed.appendChild(el);
                    await new Promise(resolve=>setTimeout(resolve,10));
                }
                observer.disconnect();return values;
            }""")
            if len(xs)!=200: raise RuntimeError("missed synthetic event")
            xs.sort()
            print(json.dumps({"synthetic_only":True,"events":len(xs),"p50_ms":xs[99],"p95_ms":xs[189],"max_ms":max(xs)}))
        finally: await browser.close()
if __name__=="__main__": asyncio.run(main())
