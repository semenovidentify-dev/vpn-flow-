"""Interactive Web K feasibility probe for an owner-controlled test chat only.

Uses the official unmodified browser client. No message scraping, session export,
private client APIs, unattended channel traversal, or sending. The only observed
content is a random synthetic marker that the operator posts in their test chat.
"""
import argparse, asyncio, json, os, re, secrets, stat, time
from pathlib import Path
from urllib.parse import urlsplit

WEB_URL="https://web.telegram.org/k/"
def official_web_k(url):
    p=urlsplit(url)
    return (p.scheme=="https" and p.netloc=="web.telegram.org"
            and p.path=="/k/" and not p.query)

def private_profile(path):
    path.mkdir(mode=0o700,parents=True,exist_ok=True)
    s=path.lstat()
    if not stat.S_ISDIR(s.st_mode) or s.st_uid!=os.getuid() or s.st_mode&0o077:
        raise ValueError("Private dedicated browser directory required")
    return path

async def detect_marker(page,marker,timeout=60):
    if not re.fullmatch(r"SFTEST-[0-9a-f]{24}",marker):
        raise ValueError("Synthetic marker required")
    if not official_web_k(page.url):
        raise ValueError("Official Web K page required")
    # Only match the generated test string in the visible main pane. No content
    # enumeration, no DOM serialization, no access to storage or session keys.
    visible=page.locator("#column-center").get_by_text(marker,exact=True)
    started=time.monotonic()
    await visible.first.wait_for(state="visible",timeout=timeout*1000)
    if not official_web_k(page.url):
        raise ValueError("Unexpected navigation")
    return round(time.monotonic()-started,3)

async def main(profile):
    from playwright.async_api import async_playwright,TimeoutError
    private_profile(profile)
    async with async_playwright() as pw:
        context=await pw.chromium.launch_persistent_context(str(profile),
            headless=False,accept_downloads=False)
        try:
            page=context.pages[0] if context.pages else await context.new_page()
            await page.goto(WEB_URL,wait_until="domcontentloaded")
            print("Войдите вручную в официальный Telegram Web K. Откройте только свой тестовый канал или чат, без посторонних данных.")
            answer=await asyncio.to_thread(input,"Если чат ваш и предназначен для испытаний, введите TEST: ")
            if answer.strip()!="TEST":return 2
            marker="SFTEST-"+secrets.token_hex(12)
            print("С другого устройства отправьте в открытый тестовый чат только этот маркер:")
            print(marker,flush=True)
            print("Замер отсчитывается от запуска ожидания, включает время ручной отправки; это НЕ чистая сетевая задержка.",flush=True)
            try:
                elapsed=await detect_marker(page,marker)
                print(json.dumps({"test":"web_k_visible_marker","observed":True,
                      "elapsed_from_arm_seconds":elapsed,"live_transport_verified":False,
                      "automatic_monitoring":False}))
            except TimeoutError:
                print(json.dumps({"test":"web_k_visible_marker","observed":False,
                      "reason":"timeout_or_layout_changed","live_transport_verified":False}))
                return 1
            return 0
        finally:
            await context.close()

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--profile",type=Path,default=Path.home()/".salesflow-web-test")
    args=p.parse_args()
    raise SystemExit(asyncio.run(main(args.profile)))
