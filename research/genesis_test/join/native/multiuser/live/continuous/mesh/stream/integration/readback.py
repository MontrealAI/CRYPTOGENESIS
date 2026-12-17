"""Fresh, read-only participant checks on the #200 + #205 private integration server."""
import asyncio
import json
from pathlib import Path
import sys

from playwright.async_api import async_playwright


async def check(chrome, directory, evidence):
    root = 'https://localhost:8765'
    pin = (directory/'pin').read_text().strip()
    room = (directory/'spool/room').read_text().strip()
    rows = json.loads(evidence.read_text())['history']
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(executable_path=chrome,
            args=['--disable-gpu','--disk-cache-size=1048576','--js-flags=--optimize-for-size --no-wasm-tier-up'])
        try:
            for record in rows[-3:]:
                page = await browser.new_page(service_workers='block')
                requests = []
                page.on('request',lambda r: requests.append(r.method))
                fragment = '/'.join(['receipt',room,record['root'],record['tx']])
                lang = 'fr' if record['height']%2 else 'en'
                await page.goto(root+'/?'+lang+'&net='+pin+'#'+fragment)
                label = 'Historique vérifié' if lang=='fr' else 'Verified history'
                await page.wait_for_function("s=>document.querySelector('#status').textContent===s",arg=label,timeout=150000)
                assert await page.text_content('#height')=='#'+str(record['height'])
                assert record['tx'] in await page.text_content('#proof')
                assert 'POST' not in requests
                print('COLD', lang, record['height'], record['tx'], record['receipt'], label, flush=True)
                await page.close()
        finally:
            await browser.close()


if __name__=='__main__':
    asyncio.run(check(*map(Path,sys.argv[1:])))
