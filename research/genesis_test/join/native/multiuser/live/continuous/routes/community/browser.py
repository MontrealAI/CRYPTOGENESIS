"""Browser component tests. Playwright intercepts all network calls. No services or signers."""
import asyncio
import hashlib
import json
import mimetypes
import os
from pathlib import Path
import sys
import time
from urllib.parse import urlsplit

from playwright.async_api import async_playwright
from directory import trust, signed, Ed25519PrivateKey
from gateway import descriptor, sha
from proof_mirror import prefix, local, cid, raw, require

SITE = 'https://community.invalid'
BOOT = ['https://east.invalid', 'https://west.invalid']
NODE = 'https://mirror.invalid'


class PublicArchive:
    def __init__(self, package, name, app):
        self.path = package/name
        self.app = app
        anchor = json.loads((package/(name+'.json')).read_bytes())
        self.pins = anchor['pins']
        self.room = sha(descriptor(self.pins, SITE))
        self.m = m = json.loads(local(self.path, anchor['root']))
        self.entries = []
        for i, ref in enumerate(m['seals'], 1):
            body = json.loads(local(self.path,ref))['native_block']['body']
            self.entries.append(dict(height=i,chain=self.pins['chain'],cid=cid(prefix(m,i)),
                ids=[sha(raw(tx)) for tx in body['transactions']], requests=[]))
        require(self.entries[-1]['cid']==anchor['root'], 'Root')
        self.key = Ed25519PrivateKey.generate()
        self.pin = trust(self.pins, SITE, BOOT, self.key.public_key().public_bytes_raw())
        self.url = SITE+'/?net='+sha(self.pin)
        self.routes = signed(self.pin, self.key, dict(gateways=[NODE],proofs=[NODE],signals=[]),
                             3, 1, self.pins['cid'])
        self.reads = []
        self.writes = []
        self.height = len(self.entries)
        self.available = True
        self.online = 2

    async def handle(self, route):
        return await self.serve(route,NODE)

    async def serve(self, route, node):
        req = route.request
        u = urlsplit(req.url)
        origin = u.scheme+'://'+u.netloc
        path = u.path
        headers = {'Access-Control-Allow-Origin':SITE, 'Cache-Control':'no-store'}
        mime = 'application/json'
        if req.method != 'GET':
            self.writes.append(req.method)
            return await route.abort()
        if origin == SITE and path == '/trust.json':
            data = self.pin
        elif origin == SITE:
            file = self.app/(path[1:] or 'index.html')
            if not file.is_file() or self.app not in file.resolve().parents:
                return await route.abort()
            data = file.read_bytes()
            mime = mimetypes.guess_type(str(file))[0] or 'application/octet-stream'
        elif origin in BOOT and path == '/routes.json' and self.available:
            data = self.routes
        elif origin == node and path.startswith('/ipfs/'):
            key = path.split('/')[-1]
            data = local(self.path,key)
            self.reads.append(key)
            mime = 'application/octet-stream'
        elif origin == node and path == '/feed/'+self.room:
            now = int(time.time()*1000)
            data = raw(dict(entries=self.entries[:self.height],online=self.online,closed=False,
                       beat=now,until=now+120000,renewal=self.m['checkpoints'][self.height-1]))
        else:
            return await route.abort()
        await route.fulfill(body=data,headers=headers,content_type=mime)


async def trial(browser, app, package, name):
    a = PublicArchive(package,name,app)
    context = await browser.new_context(service_workers='block')
    await context.route('**/*',a.handle)
    page = await context.new_page()
    page.on('pageerror',lambda e:print(str(e)[:300], file=sys.stderr))
    page.on('console',lambda m:print(m.text[:500], file=sys.stderr) if m.type=='error' else None)
    page.set_default_timeout(240000)
    start = time.monotonic()
    row = a.entries[-1]
    n = row['height']
    lang = 'fr' if n==96 else 'en'
    try:
        await page.goto(a.url+'&'+lang+'#receipt/'+a.room+'/'+row['cid']+'/'+row['ids'][0])
        await page.wait_for_function("document.querySelector('#proof h2') || document.querySelector('#latest').textContent.match(/Unable|impossible/)")
        proof = await page.locator('#proof').text_content()
        require(row['ids'][0] in proof and row['cid'] in proof,'Receipt')
        require(await page.locator('#join').is_hidden(), 'Unexpected Join')
        result = dict(height=n, lang=lang, root=row['cid'], tx=row['ids'][0], reads=len(a.reads),
                      elapsed_ms=round((time.monotonic()-start)*1000), browser=browser.version)
        print(json.dumps(result),flush=True)
        require(not a.writes,'Write attempt')
    finally:
        await context.close()


async def main():
    app, package = map(lambda s: Path(s).resolve(),sys.argv[1:3])
    async with async_playwright() as driver:
        browser = await driver.chromium.launch(executable_path=os.environ['CHROMIUM'],args=['--disable-gpu'])
        try:
            for name in sys.argv[3:]:
                await trial(browser,app,package,name)
        finally:
            await browser.close()


if __name__=='__main__':
    asyncio.run(main())
