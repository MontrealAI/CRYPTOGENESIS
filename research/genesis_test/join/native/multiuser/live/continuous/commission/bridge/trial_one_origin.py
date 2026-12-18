"""No socket. Real Chromium workers against an in-process HTTPS request fixture."""
import asyncio
from contextlib import closing
import hashlib
import os
from pathlib import Path
import sys
import tempfile
import time
from urllib.parse import urlsplit

from aiohttp import web
from aiohttp.test_utils import make_mocked_request
from multidict import CIMultiDict
from playwright.async_api import async_playwright
sys.path.insert(0,str(Path(__file__).resolve().parent))
from one_origin import Reader, TX, meter, window, ro, digest

HOST = 'receipt.invalid'
URL = 'https://' + HOST


def totals(db):
    with closing(ro.connect(db)) as c:
        return c.execute('select active,quota.remaining,bytes,reads,static_budget.remaining,deadline '
                         'from quota,static_budget,trial').fetchone()


async def run(pocket,chrome,root,reader_factory=Reader):
    with chrome.open('rb') as f:
        assert hashlib.file_digest(f,'sha256').hexdigest()=='78af8b346e62fd075f14f898754c867a217302095cac0efb5560f9307aff3121'
    state = root/'quota'
    reader = reader_factory(pocket,state,HOST)
    ro.inventory(state,window.approved(),36,36*ro.MAX)
    meter.prepare(state,reader.static)
    start=time.time_ns()
    window.arm(state,HOST,URL,utc_window=(start,start+window.DURATION_NS))
    initial=totals(state)
    print('app',[(path,len(data),digest(data)) for path,data in reader.static.items()],flush=True)
    seen=[]
    damaged=False

    async def serve(route):
        request=route.request
        target=urlsplit(request.url)
        if target.scheme!='https' or target.netloc!=HOST:
            return await route.abort()
        path=target.path+('?' + target.query if target.query else '')
        h=CIMultiDict(await request.all_headers())
        h['Host']=HOST
        req=make_mocked_request(request.method,path,headers=h,sslcontext=True,loop=asyncio.get_running_loop())
        try:
            response=await reader.handle(req)
        except web.HTTPException as exc:
            print('refused',path,exc.status,flush=True)
            return await route.fulfill(status=exc.status,body=b'')
        buf=response.body
        seen.append(path)
        if damaged and path in reader.proofs:
            buf=bytes([buf[0]^1])+buf[1:]
        await route.fulfill(status=200,body=buf,headers={**response.headers,'Content-Length':str(len(buf))})

    async with async_playwright() as pw:
        browser=await pw.chromium.launch(executable_path=str(chrome),args=['--disable-background-networking','--no-proxy-server'])
        async def one(fr,fail=False):
            page=await browser.new_page(locale='fr-CA' if fr else 'en-CA',service_workers='block',
                 **(dict(is_mobile=True,has_touch=True,viewport=dict(width=390,height=844)) if fr else {}))
            try:
                await page.route('**/*',serve)
                page.on('pageerror', lambda e:print(str(e)[:150],flush=True))
                page.on('console', lambda m:print(m.text[:180],flush=True) if m.type=='error' else None)
                await page.goto(URL+'/')
                assert await page.inner_text('#verify')==('Vérifier' if fr else 'Verify')
                await page.locator('#verify').click()
                await page.wait_for_function("['verified','failed'].includes(document.body.dataset.state)",timeout=320000)
                print(await page.inner_text('#status'),flush=True)
                if fail:
                    assert await page.get_attribute('body','data-state')=='failed'
                    assert not await page.text_content('code')
                else:
                    assert await page.inner_text('#status')==('Vérifié — Bloc 2 — 100 TEST reçus' if fr else 'Verified — Block 2 — 100 TEST received')
                    assert await page.text_content('code')==TX
                    assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            finally:
                await page.close()
        try:
            async with asyncio.TaskGroup() as group:
                for fr in (False,True):
                    group.create_task(one(fr))
            assert all(seen.count(k)==2 for k in reader.proofs)
            after=totals(state)
            assert after==(1,18,18*ro.MAX,4,meter.LIMIT-2*sum(map(len,reader.static.values())),initial[-1])
            print('paired totals',after[:-1],flush=True)
            reader=reader_factory(pocket,state,HOST)
            assert totals(state)==after
            await one(False)
            damaged=True
            await one(True,True)
            assert totals(state)[1:3]==(8,8*ro.MAX)
        finally:
            await browser.close()
    key=next(iter(reader.proofs))
    for _ in range(8):
        await reader.read(key)
    try:
        await reader.read(key)
        raise AssertionError('37th served')
    except web.HTTPServiceUnavailable:
        pass
    assert totals(state)[1:3]==(0,0)
    window.stop(state)
    reader=reader_factory(pocket,state,HOST)
    for path in ('/',key):
        try:
            await reader.read(path)
            raise AssertionError('Restart after stop')
        except web.HTTPServiceUnavailable:
            pass
    assert totals(state)[-1]==initial[-1]
    print('PASS restart, corruption refusal, 37th refused, explicit stop persisted')


if __name__=='__main__':
    if not __debug__ or os.geteuid()==0 or not sys.flags.isolated:
        raise SystemExit('Use python -I -B unprivileged')
    os.umask(0o077)
    with tempfile.TemporaryDirectory() as directory:
        asyncio.run(run(*map(Path,sys.argv[1:]),Path(directory)))
