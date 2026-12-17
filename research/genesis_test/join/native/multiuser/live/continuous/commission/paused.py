"""Chromium check against the downloaded h13 public receipt while all directories are unavailable."""
import asyncio
from pathlib import Path
import json
import sys
import mimetypes
from playwright.async_api import async_playwright
from hashlib import sha256
from base64 import b64encode

async def check(node,client,exe):
    live=node/'research/genesis_test/join/native/multiuser/live'
    sys.path[:0]=[str(live),str(live/'continuous')]
    from gateway import descriptor, sha
    from exercise import raw
    origin='https://participant.invalid'
    d=json.loads((node/'h13.json').read_bytes())
    session=descriptor(d['pins'],origin)
    trust=raw(dict(schema='join-trust-1',key=b64encode(bytes(range(32))).decode(),session=json.loads(session),
                   minimum=1,bootstrap=['https://a.invalid','https://b.invalid']))
    manifest=json.loads((node/'h13'/d['root']).read_bytes())
    refs=[d['root'],manifest['profile'],*manifest['seals'],*manifest['checkpoints'],*manifest['receipts']]
    tx='8e416471e305be87f1d5862c2321c4e008e186abcf26876c1ee5d792ba802455'
    proof=raw(dict(format='sovereign-test-proof-1',room=sha(session),session=session.decode(),
                   tx=tx,root=d['root'],blocks={k:(node/'h13'/k).read_text() for k in refs}))
    async def intercept(route):
        url=route.request.url.split('?')[0]
        if url==origin+'/trust.json':return await route.fulfill(body=trust,content_type='application/json')
        if url.startswith(origin+'/'):
            path=client/(url[len(origin)+1:] or 'index.html')
            if path.is_file():
                return await route.fulfill(body=path.read_bytes(),content_type=mimetypes.guess_type(path)[0] or 'application/octet-stream')
        await route.abort()
    if not __debug__:raise RuntimeError('Assertions required')
    async with async_playwright() as pw:
        b=await pw.chromium.launch(executable_path=exe)
        try:
            results=[]
            for lang,width,msg in [('en',1120,'Verified locally'),('fr',390,'Vérifié localement')]:
                p=await b.new_page(viewport=dict(width=width,height=825))
                await p.route('**/*',intercept)
                await p.goto(origin+'/?'+lang+'&net='+sha(trust))
                await p.wait_for_selector('#info button')
                assert await p.locator('#join').get_attribute('href') is None
                await p.click('#verify')
                await p.locator('#file').set_input_files(dict(name='proof.json',mimeType='application/json',buffer=proof))
                await p.wait_for_function("v=>document.getElementById('result').textContent.includes(v)",arg=tx,timeout=150000)
                text=await p.locator('#result').text_content()
                assert msg in text and '#13' in text
                assert await p.locator('#join').get_attribute('href') is None
                assert await p.evaluate('document.documentElement.scrollWidth<=innerWidth')
                results.append(dict(language=lang,width=width,height=13,join=False,transaction=tx))
                await p.close()
            print(json.dumps(dict(scope='Archived only, intercepted requests, no device evidence',
                       chromium=b.version,sha256=sha256(Path(exe).read_bytes()).hexdigest(),checks=results)))
        finally:
            await b.close()

if __name__=='__main__':
    asyncio.run(check(*[Path(p).resolve() for p in sys.argv[1:]]))
