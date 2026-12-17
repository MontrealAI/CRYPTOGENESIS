"""Archived prefix on an inactive, signer-free private gateway. No grant or submission."""
import asyncio
from contextlib import AsyncExitStack
from pathlib import Path
import json
import os
import shutil
import sys
import tempfile
from playwright.async_api import async_playwright


async def verify(kit, bundle, fixture):
    assert __debug__
    original='authorizeFront' not in (bundle/'web/discovery.js').read_text()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        os.environ['HOME'] = str(root)
        x = root/'spool'
        out = x/'out'
        out.mkdir(parents=True)
        (x/'in').mkdir()
        (x/'tls').mkdir()
        for name in ('trust.json','routes.json','pin','spool/room','spool/out/pins'):
            shutil.copyfile(fixture/name, root/name)
        pins = json.loads((out/'pins').read_text())
        room = (x/'room').read_text().strip()
        manifest = json.loads((fixture/'spool/out'/pins['cid']).read_bytes())
        for key in (pins['cid'], manifest['profile'], *(manifest[p][0] for p in ('seals','checkpoints','receipts'))):
            shutil.copyfile(fixture/'spool/out'/key, out/key)
        feed = dict(entries=[dict(height=1,chain=pins['chain'],cid=pins['cid'],ids=[],requests=[])],
                    online=0, closed=True, pending=None, beat=0, until=0, renewal=None)
        tx = json.loads((out/manifest['seals'][0]).read_text())['native_block']['body']['transactions'][0]
        from hashlib import sha256
        feed['entries'][0]['ids'] = [sha256(json.dumps(tx,separators=(',',':'),sort_keys=True).encode()).hexdigest()]
        (out/'feed').write_text(json.dumps(feed))
        import subprocess
        db = root/'.pki/nssdb'
        db.mkdir(parents=True)
        subprocess.run(['certutil','-N','-d','sql:'+str(db),'--empty-password'],check=True)
        subprocess.run(['openssl','req','-x509','-newkey','rsa:3072','-nodes','-subj','/CN=localhost',
                        '-addext','subjectAltName=DNS:localhost','-days','1','-keyout',x/'tls/test.key',
                        '-out',x/'tls/test.pem'],stderr=subprocess.DEVNULL,check=True)
        ca = x/'tls/test.pem'
        subprocess.run(['certutil','-A','-d','sql:'+str(db),'-n','sample','-t','C,,','-i',ca],check=True)
        async with AsyncExitStack() as stack:
            async def launch(*args):
                p = await asyncio.create_subprocess_exec(sys.executable,*args, stdout=subprocess.DEVNULL)
                async def finish():
                    p.terminate()
                    await p.wait()
                stack.push_async_callback(finish)
            await launch(bundle/'edge.py',kit,x,root)
            for port in (8871,8872,8873):
                await launch(bundle/'front.py', str(port),room,ca,ca,x/'tls/test.key',bundle/'web')
            driver=await stack.enter_async_context(async_playwright())
            b=await driver.chromium.launch(executable_path=kit/'chromium',args=['--disable-gpu','--js-flags=--optimize-for-size --no-wasm-tier-up'])
            stack.push_async_callback(b.close)
            for port in (8873,8871,8872):
                page=await b.new_page()
                posts=[]
                page.on('request',lambda r: posts.append('POST') if r.method=='POST' else None)
                pin=(root/'pin').read_text().strip()
                await page.goto(f'https://localhost:{port}/?en&net='+pin)
                await page.wait_for_function("""document.querySelector('#latest').textContent==='Unable to verify' ||
                                              document.querySelector('#height').textContent==='#1'""", timeout=16000)
                print('READONLY',port,await page.inner_text('#status'),await page.inner_text('#height'),
                      await page.inner_text('#latest'),len(posts),'writes',flush=True)
                assert not posts and await page.get_attribute('#join','href') is None
                if port!=8873 and not original:
                    assert await page.inner_text('#height')=='#1'
                else:
                    assert await page.inner_text('#latest')=='Unable to verify'
                await page.close()


if __name__=='__main__':
    asyncio.run(verify(*map(Path,sys.argv[1:])))
