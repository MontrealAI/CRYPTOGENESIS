"""Isolated Chromium regression. Network requests are restricted to test files."""
import asyncio
import hashlib
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit

from playwright.async_api import async_playwright
from verify_followup import corrected


async def run(chrome, web, directory, ledger):
    pin = (directory/'pin').read_text().strip()
    room = (directory/'spool/room').read_text().strip()
    row = json.loads(ledger.read_bytes())['history'][-3]
    cid, tx = row['root'], row['tx']
    original = (web/'phone.js').read_bytes()
    candidate = corrected(original)
    print('phone.js candidate SHA256', hashlib.sha256(candidate).hexdigest(), flush=True)
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(executable_path=chrome, args=['--disable-gpu',
            '--disk-cache-size=1048576','--js-flags=--optimize-for-size --no-wasm-tier-up'])
        for updated in [False, True]:
            page = await browser.new_page(service_workers='block')
            writes = []

            async def route(r):
                url = urlsplit(r.request.url)
                p = url.path
                if r.request.method != 'GET':
                    writes.append(r.request.method)
                    return await r.abort()
                if url.netloc != 'localhost:8765':
                    return await r.abort()
                if p == '/phone.js':
                    return await r.fulfill(body=candidate if updated else original,content_type='text/javascript')
                if p in ['/trust.json','/routes.json']:
                    return await r.fulfill(path=directory/p[1:])
                if re.fullmatch('/ipfs/bafkrei[a-z2-7]{52}',p):
                    return await r.fulfill(path=directory/'spool/out'/p[6:])
                f = (web/p[1:]).resolve()
                if web.resolve() in f.parents and f.is_file():
                    return await r.fulfill(path=f)
                await r.abort()

            await page.context.route('**/*',route)
            await page.goto(f'https://localhost:8765/wallet.html?fr&net={pin}#receipt/{cid}/{tx}')
            await page.wait_for_function("['checked','fail','missing','closed'].includes(msg)",timeout=120000)
            result = await page.evaluate('msg')
            print('candidate' if updated else 'original','fr',row['height'],tx,result,flush=True)
            if updated:
                assert result == 'checked'
                await page.wait_for_selector('#proof #link')
                assert tx in await page.text_content('#ref')
                await page.evaluate("()=>{window.copied='';copy=s=>window.copied=s}")
                await page.click('#link')
                assert await page.evaluate('window.copied') == f'https://localhost:8765/?net={pin}#receipt/{room}/{cid}/{tx}'
                assert await page.is_hidden('#home')
                print('verified receipt link, no wallet opened',flush=True)
            else:
                assert result == 'fail'
            assert not writes
            await page.close()
        await browser.close()


if __name__ == '__main__':
    asyncio.run(run(*map(Path,sys.argv[1:])))
