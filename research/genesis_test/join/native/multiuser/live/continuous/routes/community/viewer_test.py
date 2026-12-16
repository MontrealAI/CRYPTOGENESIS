"""Exercise automatic discovery, signed replacement and two missed blocks in Chromium.
The feed is an intercepted projection. Historical checks never require a fresh witness.
"""
import asyncio
from pathlib import Path
import json
import os
import sys
from tempfile import TemporaryDirectory

from browser import PublicArchive, SITE, NODE, require, signed, async_playwright
from readback import extract


async def trial(browser, root, app):
    a=PublicArchive(root,'overlap',app)
    ctx=await browser.new_context(service_workers='block')
    replacement='https://replacement.invalid'
    switched=False
    served=[]
    async def handle(route):
        nonlocal switched
        url=route.request.url
        if switched and url.startswith(NODE+'/'):
            return await route.abort()
        if url.startswith(replacement+'/'):
            served.append(url[len(replacement):].split('?')[0])
            # Both logical providers use the exact same local archive.
            return await a.serve(route,replacement)
        return await a.handle(route)
    await ctx.route('**/*',handle)
    try:
        page=await ctx.new_page()
        page.set_default_timeout(60000)
        a.height=3
        await page.goto(a.url+'&en')
        await page.wait_for_function("document.querySelector('#height').textContent==='#3'&&!waiting")
        require(not await page.locator('#join').get_attribute('href'),'Below quorum')
        original=await page.evaluate('performance.timeOrigin')
        a.routes=signed(a.pin,a.key,dict(gateways=[replacement],proofs=[replacement],signals=[]),
                        4,3,a.entries[2]['cid'])
        switched=True
        a.height=5
        # Normal foregrounding invalidates the discovery timer. Polling remains automatic.
        await page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        await page.wait_for_function("document.querySelector('#height').textContent==='#5'&&!waiting")
        require(original==await page.evaluate('performance.timeOrigin'),'Navigation')
        require(not await page.locator('#join').get_attribute('href'),'False readiness')
        paths=[s for s in served if s.startswith('/ipfs/')]
        require(len(paths)==8,'Unexpected object reads')
        first=a.entries[1]
        fresh=await browser.new_context(service_workers='block')
        try:
            await fresh.route('**/*',handle)
            reader=await fresh.new_page()
            await reader.goto(a.url+'&fr#receipt/'+a.room+'/'+first['cid']+'/'+first['ids'][0])
            await reader.locator('#proof h2').wait_for()
            require(first['ids'][0] in await reader.locator('#proof').text_content(),'Old receipt')
        finally:
            await fresh.close()
        require(not a.writes,'Write attempted')
        print(json.dumps(dict(scope='In-memory routes and one archive only',browser=browser.version,
              first=3,last=5,directory=4,reads=len(paths),reload=False,join=False,
              old_receipt=first['ids'][0],old_root=first['cid'])))
    finally:
        await ctx.close()


async def main():
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        extract('overlap',root)
        async with async_playwright() as pw:
            browser=await pw.chromium.launch(executable_path=os.environ['CHROMIUM'],args=['--disable-gpu'])
            try:
                await trial(browser,root,Path(sys.argv[1]).resolve())
            finally:
                await browser.close()


if __name__=='__main__':
    asyncio.run(main())
