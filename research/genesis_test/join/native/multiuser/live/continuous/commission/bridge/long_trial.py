"""Height-12 transition on disposable TEST only. No guest operation."""
import asyncio
from contextlib import AsyncExitStack
import json
import os
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'sustain'),str(HERE.parent/'single_host')]
from playwright.async_api import async_playwright
from edge import entrance, require, digest, ROOT
from private_service import Binding, enroll

from trial import prepare, start, stop, load


async def main(kit, fronts, client, run, *, sustained):
    require(sustained, 'Use fresh long lab')
    sys.path.append(str(kit/'lib'))
    prepare(run, kit)
    signer = await start(kit, run, 1)
    try:
        room = subprocess.check_output([kit/'run','identity','https://localhost:8765'],cwd=kit).decode().strip()
        (run/'spool/room').write_text(room+'\n')
        spool = run/'spool'
        (spool/'tls').mkdir()
        for extension in ('pem','key'):
            os.link(run/('server.'+extension),spool/'tls'/('test.'+extension))
        live = kit/'repo/research/genesis_test/join/native/multiuser/live'
        sys.path[:0] = [str(live),str(live/'continuous')]
        from gateway import descriptor
        session = json.loads(descriptor(load(spool/'out/pins'),'https://localhost:8765'))
        pin = enroll(run,session,room,12)
        async with AsyncExitStack() as stack:
            services = await stack.enter_async_context(AsyncExitStack())
            directory = await entrance(services,kit,fronts,client,run,installed=Binding(run,spool,pin))
            driver = await stack.enter_async_context(async_playwright())
            browser = await driver.chromium.launch(executable_path=str(kit/'chromium'),args=[
                '--disable-gpu','--no-proxy-server','--disable-background-networking',
                '--disk-cache-size=1048576','--js-flags=--optimize-for-size --no-wasm-tier-up'])
            stack.push_async_callback(browser.close)
            from wallets import first, returned
            require(digest(directory.trust)==pin, 'Trust anchor changed')
            from wallets import new,balance,verify,quote
            def rows():
                return load(spool/'out/feed')['entries']
            async def create(lang, port=8871):
                p,url=await new(browser,lang,pin)
                await p.goto(url.replace(':8871',':'+str(port)))
                await p.click('#join[href]')
                await p.click('#create')
                await p.click('#get:enabled')
                await balance(p,100)
                print('GRANT',len(rows()),port)
                return p
            async def transfer(p,amount,after):
                await quote(p,amount)
                await p.click('#send')
                await balance(p,after)
                print('TRANSFER',len(rows()),after,await verify(p))
            p=await create('en')
            for step in range(1,4):
                await transfer(p,1,100-step*10)
            await p.context.close()
            require(len(rows())==5,'Initial history')
            print('DRAIN at five')
            await services.aclose()
            current,signer=signer,None
            await stop(kit,current)
            before=rows()
            version=directory.version
            (spool/'PAUSE').touch(exist_ok=False)
            from extend import extend
            extend(run,spool,room,before[-1]['cid'],12,32,apply=not sustained)
            services = await stack.enter_async_context(AsyncExitStack())
            binding=Binding(run,spool,pin)
            from unittest.mock import patch
            from capacity import Limits, Capacity
            from proofs import Pair
            from compose import combined
            pair=Pair(run/'proofs',spool/'out',session['pins'])
            stack.callback(pair.close)
            pair.update()
            limits=Limits(8,1000,256<<20,32<<20,1<<20,2048)
            def successor(d,out,ceiling,managed,*,capacity=None):
                require(managed and ceiling==12 and out==spool/'out' and capacity is None,'Unexpected binding')
                return combined(d,out,limits,pair)
            with patch('edge.policy',successor):
                directory=await entrance(services,kit,fronts,client,run,installed=binding)
            require(digest(directory.trust)==pin and directory.version>version,'Route renewal')
            print('REOPENED both fronts and shared relay, same trust pin')

            await asyncio.to_thread(subprocess.run,[kit/'run','verify'],cwd=kit,check=True)
            signer = await start(kit, run, 5)
            require(load(run/'spool/out/feed')['entries']==before, 'Prefix regression')
            (spool/'PAUSE').unlink()
            for initial,count in [(6,9),(16,9),(26,4)]:
                p=await create('en')
                require(len(rows())==initial,'Grant height')
                for step in range(1,count+1):
                    await transfer(p,1,100-step*10)
                await p.context.close()
            require(len(rows())==30,'Prepayment boundary')
            from long_gap import exercise
            await exercise(browser,room,pin,run,pair,services,stack,kit,fronts,client,successor,create,transfer,rows)
    finally:
        if signer is not None:
            await stop(kit, signer)

if __name__=='__main__':
    os.umask(0o077)
    require(len(sys.argv)==6 and sys.argv[1] in ('--fresh-lab','--fresh-long-lab') and os.geteuid()!=0
            and __debug__ and sys.flags.isolated and sys.dont_write_bytecode, 'Use the unprivileged private lab command')
    inputs = list(map(Path,sys.argv[2:]))
    require(all(p.is_absolute() and p.resolve()==p for p in inputs), 'Use direct absolute paths')
    require(not any(Path(p).exists() for p in ('/var/lib/join-test','/var/lib/join-room','/opt/join-test')),
            'Use a separate lab guest')
    asyncio.run(main(*inputs,sustained=sys.argv[1]=='--fresh-long-lab'))
