"""Private archived prefixes only. No clock overrides, live endpoint or delegated signers."""
import asyncio
import json
import os
from pathlib import Path
import secrets
import sys
import time

from browser import PublicArchive, SITE, async_playwright, require, BOOT, NODE, signed


async def test(browser, app, package, name):
    a = PublicArchive(package,name,app)
    n = len(a.entries)
    a.height = n-2
    url = SITE+'/wallet.html?fr&net='+a.url.split('=')[1]+'#'+a.room
    ctx = await browser.new_context(service_workers='block')
    await ctx.route('**/*',a.handle)
    p = await ctx.new_page()
    p.set_default_timeout(180000)
    p.on('pageerror',lambda e:print(str(e)[:400],file=sys.stderr))
    start = time.monotonic()
    await p.goto(url)
    await p.locator('#create').click()
    await p.wait_for_function('!busy')
    if not await p.evaluate('!!view'):
        print(await p.locator('#status').text_content(),len(a.reads),file=sys.stderr)
        raise RuntimeError('No historical view')
    await p.wait_for_function('view.height==='+str(n-2))
    elapsed = round((time.monotonic()-start)*1000)
    require(await p.locator('#balance').text_content()=='—' and
            await p.locator('#get').is_disabled() and await p.locator('#pay').is_disabled() and
            await p.locator('#jobs').is_hidden(),'Closed wallet')
    account = await p.locator('#account').text_content()
    require(account.startswith('guest-'),'Local key derivation')
    initial = len(a.reads)
    a.height = n
    start = time.monotonic()
    await p.locator('#refresh').click()
    await p.wait_for_function('!busy&&view.height==='+str(n))
    delta = round((time.monotonic()-start)*1000)
    keys = a.reads[initial:]
    expected = [a.entries[-1]['cid']]+[ref for topic in ('seals','checkpoints','receipts') for ref in a.m[topic][-2:]]
    require(sorted(keys)==sorted(expected),'Downloaded old blocks')
    require('#'+str(n) in await p.locator('#origin').text_content(),'Last height')
    require(await p.locator('#balance').text_content()=='—','False current balance')
    a.available=False
    await p.evaluate('routes.refresh()')
    a.available=True
    orig=a.routes
    a.routes=signed(a.pin,a.key,dict(gateways=[NODE],proofs=[NODE],signals=[]),2,1,a.pins['cid'])
    require(await p.evaluate('routes.refresh().then(()=>false,()=>true)'),'Directory rollback')
    a.routes=orig
    await p.evaluate('routes.refresh()')
    a.height=n-1
    await p.locator('#refresh').click()
    await p.wait_for_function('!busy')
    require(await p.evaluate('view.height==='+str(n)+'&&!writable()'),'Rollback')
    a.height=n
    restored=False
    if name=='h13':
        password=secrets.token_urlsafe(24)
        await p.locator('#recovery summary').click()
        await p.locator('#savePass').fill(password)
        async with p.expect_download() as save:
            await p.locator('#backup').click()
        backup=await save.value
        ctx2=await browser.new_context(service_workers='block')
        try:
            await ctx2.route('**/*',a.handle)
            restored_page=await ctx2.new_page()
            restored_page.set_default_timeout(90000)
            await restored_page.goto(url)
            await restored_page.locator('#restore').click()
            await restored_page.locator('#file').set_input_files(await backup.path())
            await restored_page.locator('#pass').fill(password)
            await restored_page.locator('#importNow').click()
            await restored_page.wait_for_function('!busy&&view?.height===13')
            restored=await restored_page.locator('#account').text_content()==account
            require(restored,'Changed wallet')
        finally:
            await ctx2.close()
            await backup.delete()
    await ctx.close()
    require(not a.writes,'Unexpected write')
    print(json.dumps(dict(archive=name,cold_height=n-2,cold_reads=initial,cold_ms=elapsed,
          last_height=n,additional_reads=len(keys),additional_ms=delta,write_attempts=len(a.writes),
          same_wallet_fresh_context=restored if name=='h13' else None,
          signed_cache=True,rollback_refused=True,paused=True,browser=browser.version)),flush=True)


async def main():
    app, package=map(lambda s:Path(s).resolve(),sys.argv[1:3])
    async with async_playwright() as pw:
        browser=await pw.chromium.launch(executable_path=os.environ['CHROMIUM'],args=['--disable-gpu'])
        try:
            for name in sys.argv[3:]:
                await test(browser,app,package,name)
        finally:
            await browser.close()


if __name__=='__main__':
    asyncio.run(main())
