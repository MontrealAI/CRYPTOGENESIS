"""Height-12 transition on disposable TEST only. No guest operation."""
import asyncio
from contextlib import AsyncExitStack
import json
import os
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'single_host')]
from playwright.async_api import async_playwright
from edge import entrance, require, digest, ROOT
from private_service import Binding, enroll

from trial import prepare, start, stop, load


def managed_factory(spool, room, limits):
    from ongoing import ongoing

    def successor(d, out, ceiling, managed, *, capacity=None):
        require(managed is True and ceiling == 12 and out == spool/'out' and capacity is None,
                'Unexpected binding')
        return ongoing(d, out, limits, approved_room=room)
    return successor


async def main(kit, fronts, client, run, *, sustained):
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
            state = await first(browser, room, pin, run)
            from wallets import new, quote, balance, verify
            p,url=await new(browser,'en',pin)
            await p.goto(url)
            await p.click('#join[href]')
            await p.click('#create')
            await p.click('#get:enabled')
            await balance(p,100)
            def rows():
                return load(spool/'out/feed')['entries']
            for h in range(7,13):
                await quote(p,1)
                await p.click('#send')
                if h<12:
                    await balance(p,100-(h-6)*10)
                    await verify(p)
                else:
                    async with asyncio.timeout(180):
                        while len(rows())<12:
                            await asyncio.sleep(.25)
                require(len(rows())==h,'Unexpected height')
                print('Payment',h)
            require(await p.evaluate("async path=>(await fetch(path,{method:'POST'})).status",'/turn/'+room)==503,
                    'Limit not enforced')
            print('Height 12 closed')
            await p.context.close()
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
            if sustained:
                # Inject the successor into this disposable process only. Unchanged
                # #215 files, route key and stopped policy permit independent comparison.
                from unittest.mock import patch
                from capacity import Limits, Capacity
                limits=Limits(5,1000,256<<20,32<<20,1<<20,2048)
                successor=managed_factory(spool,room,limits)
                with patch('edge.policy',successor):
                    directory=await entrance(services,kit,fronts,client,run,installed=binding)
            else:
                directory=await entrance(services,kit,fronts,client,run,installed=binding)
            require(digest(directory.trust)==pin and directory.version>version,'Route renewal')
            print('REOPENED both fronts and shared relay, same trust pin')
            await returned(browser, room, pin, run, state, offline=True)
            await asyncio.to_thread(subprocess.run,[kit/'run','verify'],cwd=kit,check=True)
            signer = await start(kit, run, 12)
            require(load(run/'spool/out/feed')['entries']==before, 'Prefix regression')
            (spool/'PAUSE').unlink()
            if sustained:
                meter=Capacity(spool/'out',session,limits)
                for lang,base in [('fr',13),('en',23)]:
                    p,url=await new(browser,lang,pin)
                    await p.goto(url)
                    await p.click('#join[href]')
                    await p.click('#create')
                    await p.click('#get:enabled')
                    await balance(p,100)
                    require(len(rows())==base,'Grant')
                    print('GRANT',base,meter.inspect())
                    for step in range(1,10):
                        await quote(p,1)
                        await p.click('#send')
                        await balance(p,100-10*step)
                        await verify(p)
                        require(len(rows())==base+step,'Payment')
                        print('TRANSFER',base+step,meter.inspect())
                    await p.context.close()
                require(meter.inspect()['available']==0,'Grant cap')
            await returned(browser, room, pin, run, state, offline=False)
            final = load(run/'spool/out/feed')['entries']
            require(final[:12]==before and len(final)==(33 if sustained else 13) and directory.version>version, 'Continuity')
            print('ROUTE versions',version,directory.version)
    finally:
        if signer is not None:
            await stop(kit, signer)
    for source, dest, name in ((run/'spool/out',[run/'copy'],'original'),(run/'copy',[],'copy')):
        result = subprocess.check_output(['bash',ROOT/'overlap/audit.sh',kit,source,
                                         final[0]['cid'],final[-1]['cid'],*dest])
        (run/(name+'.json')).write_bytes(result)
    require((run/'original.json').read_bytes()==(run/'copy.json').read_bytes(), 'Cold replay mismatch')
    report = load(run/'original.json')
    accounts=[10,10,40,70,86] if sustained else [40,70,86]
    require(report['balances']==accounts and report['objects']==4*len(final)+1,'Reconciliation')
    require(report['blocks'][-1]['amount']==5 and report['blocks'][-1]['fee']==9,'Final payment')
    print('PASS one host, two signer sessions',len(final),'blocks',report['objects'],'objects',accounts)


if __name__=='__main__':
    os.umask(0o077)
    require(len(sys.argv)==6 and sys.argv[1] in ('--fresh-lab','--fresh-long-lab') and os.geteuid()!=0
            and __debug__ and sys.flags.isolated and sys.dont_write_bytecode, 'Use the unprivileged private lab command')
    inputs = list(map(Path,sys.argv[2:]))
    require(all(p.is_absolute() and p.resolve()==p for p in inputs), 'Use direct absolute paths')
    require(not any(Path(p).exists() for p in ('/var/lib/join-test','/var/lib/join-room','/opt/join-test')),
            'Use a separate lab guest')
    asyncio.run(main(*inputs,sustained=sys.argv[1]=='--fresh-long-lab'))
