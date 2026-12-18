"""Offline browser regression against the desktop output."""
import asyncio
from pathlib import Path
import sys
from playwright.async_api import async_playwright


async def run(chrome, page):
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(executable_path=chrome, args=['--disable-background-networking'])
        async def verify(fr):
            tab = await browser.new_page(offline=True, locale='fr-CA' if fr else 'en-CA',
                viewport={'width':390 if fr else 1200,'height':850})
            requests = []
            tab.on('request', lambda r: requests.append(r.url.split(':')[0]))
            await tab.goto(Path(page).resolve().as_uri())
            assert 'Helia' in await tab.inner_text('.facts')
            assert await tab.evaluate('document.documentElement.scrollWidth <= innerWidth')
            await tab.locator('#verify').click()
            await tab.wait_for_function("['failed','verified'].includes(document.body.dataset.state)",timeout=310000)
            text = await tab.inner_text('#status')
            assert text == ('Vérifié — Bloc 2 — 100 TEST reçus' if fr else 'Verified — Block 2 — 100 TEST received')
            assert await tab.text_content('code') == '2e4e536e16de5c2f5e9844fa6ad8606e6b55cd9cef687edd0084d808304e7680'
            assert set(requests) <= {'file','blob','data'}
            print(text, requests)
            await tab.close()
        try:
            await asyncio.gather(verify(False), verify(True))
        finally:
            await browser.close()


if __name__ == '__main__':
    if not __debug__:
        sys.exit('Requires assertions')
    asyncio.run(run(*sys.argv[1:]))
