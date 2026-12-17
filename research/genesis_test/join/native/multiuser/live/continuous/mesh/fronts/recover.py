"""After the signer and both proxies exit, verify h2 and h7 from a standalone static copy."""
import asyncio
import base64
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import ssl
import subprocess
import sys
import tempfile

from aiohttp import web
from playwright.async_api import async_playwright


async def verify(kit, bundle, fixture, public, evidence):
    if not __debug__:
        raise RuntimeError('Assertions required')
    observations = json.loads((evidence/'observations.json').read_bytes())
    ledger = (evidence/'ledger.json').read_bytes()
    assert sha256(ledger).hexdigest() == observations['native_audit']
    records = json.loads(ledger)['history']
    # The application, directory and first-chain pins are separate inputs to the cold client.
    manifest = json.loads((evidence/'FRONTS.json').read_bytes())
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        os.environ['HOME'] = str(root)
        site = root/'web'
        (site/'ipfs').mkdir(parents=True)
        for name, digest in manifest['files'].items():
            if name.startswith('web/'):
                src = bundle/name
                assert sha256(src.read_bytes()).hexdigest()==digest
                (root/name).parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(src, root/name)
        for path in public.iterdir():
            if re.fullmatch('bafkrei[a-z2-7]{52}',path.name):
                data=path.read_bytes()
                assert len(data)<=1048576
                address='b'+base64.b32encode(bytes([1,85,18,32])+sha256(data).digest()).decode().lower().rstrip('=')
                assert path.name==address
                (site/'ipfs'/address).write_bytes(data)
        assert len(list((site/'ipfs').iterdir()))==observations['public_objects']
        for name, key in [('trust.json','trust'),('routes.json','directory')]:
            data=(fixture/name).read_bytes()
            assert sha256(data).hexdigest()==observations[key]
            (site/name).write_bytes(data)
        cert, key = root/'cert.pem', root/'key.pem'
        subprocess.run(['openssl','req','-x509','-newkey','rsa:3072','-nodes','-subj','/CN=localhost',
                        '-addext','subjectAltName=DNS:localhost','-days','1','-keyout',key,
                        '-out',cert],stderr=subprocess.DEVNULL,check=True)
        db=root/'.pki/nssdb'
        db.mkdir(parents=True)
        subprocess.run(['certutil','-N','-d','sql:'+str(db),'--empty-password'],check=True)
        subprocess.run(['certutil','-A','-d','sql:'+str(db),'-n','archive','-t','C,,','-i',cert],check=True)
        ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(cert,key)
        app=web.Application()
        app.router.add_get('/',lambda _: web.FileResponse(site/'index.html'))
        app.router.add_static('/', site)
        runner=web.AppRunner(app,access_log=None)
        await runner.setup()
        try:
            # A single surviving route, with no feed, admission, upstream proxy or signer.
            await web.TCPSite(runner,'127.0.0.1',8872,ssl_context=ctx).start()
            async with async_playwright() as pw:
                b=await pw.chromium.launch(executable_path=kit/'chromium',
                                          args=['--disable-gpu','--js-flags=--optimize-for-size --no-wasm-tier-up'])
                try:
                    for height, lang in ((2,'fr'),(7,'en')):
                        row=records[height-1]
                        page=await b.new_page(service_workers='block')
                        requests=[]
                        page.on('request', lambda req: requests.append((req.method,req.url)))
                        fragment='/'.join(['receipt',observations['room'],row['root'],row['tx']])
                        await page.goto('https://localhost:8872/?'+lang+'&net='+observations['trust']+'#'+fragment)
                        label='Historique vérifié' if lang=='fr' else 'Verified history'
                        await page.wait_for_function("s=>document.querySelector('#status').textContent===s",
                                                     arg=label,timeout=90000)
                        assert await page.inner_text('#height')=='#'+str(height)
                        assert row['tx'] in await page.text_content('#proof')
                        assert all(method=='GET' and '/feed/' not in url for method,url in requests)
                        assert any('/ipfs/'+row['receipt'] in url for method,url in requests)
                        print('ARCHIVE',height,label,row['tx'],row['receipt'],'0 POST 0 feed',flush=True)
                        await page.close()
                finally:
                    await b.close()
        finally:
            await runner.cleanup()


if __name__=='__main__':
    asyncio.run(verify(*map(Path,sys.argv[1:])))
