"""Cold replay of archived participant links with only public pins and a Helia store."""
import asyncio
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from aiohttp import ClientSession,web
from playwright.async_api import async_playwright
from replica import add_replica, gateway
from check_room import audit,HERE,read,raw,require,cid
from exercise import sha


async def run(client,chrome,store,tmp):
    e=HERE/'evidence'
    report=audit(e/'flow.json.xz',e/'witness.json.xz')
    require(report==json.loads((e/'flow.json').read_bytes()),'Unexpected history')
    require({str(p.relative_to(client)):sha(p.read_bytes()) for p in client.rglob('*') if p.is_file()}
            ==json.loads((e/'client.json').read_bytes()),'Client mismatch')
    out=tmp/'out'
    out.mkdir()
    (out/'pins').write_bytes(raw(report['pins']))
    cmd=['node',os.environ.get('RETAIN',str(HERE.parents[1]/'inherit/retain.mjs'))]
    roots=[row['root'] for row in report['events']]
    store.mkdir(mode=0o700)
    with tempfile.TemporaryDirectory() as source:
        for k,v in read(e/'flow.json.xz')['blocks'].items():
            require(cid(v.encode())==k,'Bad CID')
            (Path(source)/k).write_bytes(v.encode())
        pinned=json.loads(subprocess.check_output(cmd+['pin',store,source,*roots]))
    require(json.loads(subprocess.check_output(cmd+['check',store,*roots]))==pinned,'Lost pins')
    provider=await asyncio.create_subprocess_exec(*cmd,'serve',store,stdout=asyncio.subprocess.PIPE)
    runner=None
    try:
        port=int(await provider.stdout.readline())
        origin='http://127.0.0.1:8764'
        app=add_replica(gateway(client,tmp,origin),port)
        runner=web.AppRunner(app,access_log=None)
        await runner.setup()
        await web.TCPSite(runner,'127.0.0.1',8764).start()
        async with ClientSession(origin) as c:
            room=(await (await c.get('/current')).json())['room']
        records=[]
        async with async_playwright() as driver:
            b=await driver.chromium.launch(executable_path=chrome,args=['--disable-gpu'])
            try:
                for h,lang in [(6,'en'),(10,'fr'),(11,'en')]:
                    row=report['events'][h-1]
                    link=f"/?{lang}#receipt/{room}/{row['root']}/{row['tx']}"
                    p=await b.new_page()
                    hits=set()
                    def record(r):
                        if r.headers.get('x-test-source')=='replica':
                            hits.add(r.url.split('/')[-1].split('?')[0])
                    p.on('response',record)
                    await p.goto(origin+link)
                    await p.locator('#proof h2').wait_for(state='visible',timeout=180000)
                    require(row['tx'] in await p.locator('#proof').text_content() and
                            await p.locator('#height').text_content()==f'#{h}' and
                            await p.locator('#join').is_hidden() and len(hits)==2+h*3,'Wrong proof')
                    records.append(dict(height=h,path=link,replica_reads=len(hits)))
                    await p.context.close()
                    print('Verified through Helia',h,file=sys.stderr,flush=True)
            finally:
                await b.close()
        provider.terminate()
        await provider.wait()
        async with ClientSession(origin) as c:
            async with c.get('/ipfs/'+roots[0]) as r:
                require(r.status==503,'Missing providers must fail closed')
        return dict(pinned=pinned,receipts=records,both_absent=503)
    finally:
        if runner:
            await runner.cleanup()
        if provider.returncode is None:
            provider.terminate()
            await provider.wait()


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as scratch:
        print(json.dumps(asyncio.run(run(*map(Path,sys.argv[1:]),Path(scratch))),indent=2))
