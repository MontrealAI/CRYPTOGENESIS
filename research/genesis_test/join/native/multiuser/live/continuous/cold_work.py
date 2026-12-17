"""Reopen saved Job links over local TLS, without a signing process or primary proofs."""
import asyncio
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from aiohttp import web
from playwright.async_api import async_playwright
from check_work import audit,read,HERE,raw,require,cid,JOB
from gateway import descriptor,sha
from ingress import configure,pinned
from work_trial import ORIGIN


async def inspect(client,chrome,path,tmp,*,earnings=False):
    if earnings:
        from check_earned import payments,load
        data=load(path)
        report=payments(data)
        require(len(report['events'])==13,'Incomplete post-settlement trial')
    else:
        data=read(path)
        report=audit(data)
    pins=report['pins']
    room=sha(descriptor(pins,ORIGIN))
    out=tmp/'out'
    out.mkdir()
    (out/'pins').write_bytes(raw(pins))
    home=tmp/'browser'
    subprocess.run(['sh',HERE/'local_tls.sh',home],check=True)
    store=tmp/'store'
    cmd=['node',os.environ.get('RETAIN',str(HERE.parents[1]/'inherit/retain.mjs'))]
    roots=[row['root'] for row in report['events']]
    with TemporaryDirectory(dir=tmp) as source:
        for k,v in data['blocks'].items():
            require(cid(v.encode())==k,'Wrong CID')
            (Path(source)/k).write_bytes(v.encode())
        counts=json.loads(subprocess.check_output(cmd+['pin',store,source,*roots]))
    require(json.loads(subprocess.check_output(cmd+['check',store,*roots]))==counts,'Missing proof')
    provider=await asyncio.create_subprocess_exec(*cmd,'serve',store,stdout=asyncio.subprocess.PIPE)
    runner=None
    try:
        port=int(await provider.stdout.readline())
        relay=pinned(client,tmp,ORIGIN,room,port,work_ui=True)
        runner=web.AppRunner(relay,access_log=None)
        await runner.setup()
        await web.TCPSite(runner,'127.0.0.1',8765,
                          ssl_context=configure(home/'test.pem',home/'test.key')).start()
        results=[]
        async with async_playwright() as driver:
            b=await driver.chromium.launch(executable_path=chrome,env={**os.environ,'HOME':str(home)},
                                           args=['--disable-gpu','--disk-cache-size=1048576'])
            try:
                selection=[(3,'fr'),(6,'en'),(len(roots),'fr')]
                if earnings:
                    selection=[(9,'en'),(10,'fr'),(11,'en'),(12,'fr'),(13,'en')]
                for h,lang in selection:
                    r=report['events'][h-1]
                    route=f"/?{lang}#receipt/{room}/{r['root']}/{r['tx']}"
                    page=await b.new_page(viewport={'width':390,'height':844})
                    seen=set()
                    def observe(resp):
                        if resp.headers.get('x-test-source')=='replica':
                            seen.add(resp.url.split('/')[-1].split('?')[0])
                    page.on('response',observe)
                    await page.goto(ORIGIN+route)
                    await page.locator('#proof h2').wait_for(state='visible',timeout=160000)
                    proof=await page.locator('#proof').text_content()
                    require(all(r[k] in proof for k in ('tx','root','block','settlement')),'Receipt mismatch')
                    require(await page.locator('#join').is_hidden() and len(seen)==2+h*3,'Provider mismatch')
                    if r['action']=='transfer':
                        require(str(r['amount'])+' TEST' in proof and '9 TEST' in proof,'Payment mismatch')
                    elif h>=6:
                        row=await page.locator('#events .row').first.inner_text()
                        require(JOB in row and ('Escrow ' if lang=='en' else 'Entiercement ')+
                                str(r['escrow'])+' TEST' in row,'Wrong Job escrow')
                    results.append(dict(height=h,path=route,verified_reads=len(seen)))
                    print('Replayed',h,len(seen),file=sys.stderr,flush=True)
                    await page.context.close()
            finally:
                await b.close()
        return dict(store=counts,receipts=results)
    finally:
        if runner:
            await runner.cleanup()
        if provider.returncode is None:
            provider.terminate()
            await provider.wait()


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--earnings',action='store_true')
    for name in ('client','chrome','proof'):
        parser.add_argument(name,type=Path)
    args=parser.parse_args()
    with TemporaryDirectory() as scratch:
        result=asyncio.run(inspect(args.client,args.chrome,args.proof,Path(scratch),earnings=args.earnings))
        print(json.dumps(result,indent=2))
