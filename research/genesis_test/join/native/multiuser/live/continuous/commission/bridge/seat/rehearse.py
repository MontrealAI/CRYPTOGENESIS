"""Disposable packaged signer restart and lost-acknowledgement qualification."""
import asyncio
from contextlib import AsyncExitStack
import json, ssl, sys, tempfile
from pathlib import Path
from unittest.mock import patch
import aiohttp

HERE=Path(__file__).resolve().parent
sys.path[:0]=list(map(str,(HERE,HERE.parent,HERE.parents[1]/'sustain')))
from baseline import environment,guard,verify,start,stop,require,load
from loss import interrupt,subprocess_check
from private_service import Binding
from edge import entrance,digest,ORIGINS
from capacity import Limits
from compose import combined

RUNTIME='65f9030904d5b4a515289adc77bd6e49f5e7cc8a6446187fa18823cca366ca90'

async def main(kit,fronts,web,run):
    guard()
    require(all(p.resolve()==p for p in (kit,fronts,web,run)) and (run/'baseline-sealed').is_file(),
            'Missing disposable baseline')
    environment(run)
    verify(kit,RUNTIME)
    subprocess_check(kit,'sealed')
    sys.path.append(str(kit/'lib'))
    from proofs import Pair
    from settlement import payments
    spec=load(run/'disposable-test.json')
    session,room,pin=spec['session'],spec['room'],spec['pin']
    spool=run/'spool'
    out=spool/'out'
    def feed():
        return load(out/'feed')
    original=feed()['entries']
    require(len(original)==1 and original[0]['cid']==session['pins']['cid'] and feed()['closed'],
            'Only the sealed baseline')
    tls=ssl.create_default_context(cafile=str(run/'server.pem'))
    async with AsyncExitStack() as stack:
        require(not (spool/'PAUSE').exists(),'Operator pause in force')
        work=Path(tempfile.mkdtemp(dir=run,prefix='observer-'))
        print('New observer',work.name)
        pair=Pair(work/'proofs',out,session['pins'])
        stack.callback(pair.close)
        pair.update()
        limits=Limits(5,1000,256<<20,32<<20,1<<20,2048)
        def successor(d,path,ceiling,managed,*,capacity=None):
            require(managed and ceiling==12 and path==out and capacity is None,'Wrong enrollment')
            return combined(d,out,limits,pair)
        with patch('edge.policy',successor):
            directory=await entrance(stack,kit,fronts,web,run,installed=Binding(run,spool,pin))
        require(digest(directory.trust)==pin,'Changed trust root')
        client=await stack.enter_async_context(aiohttp.ClientSession(
            connector=aiohttp.TCPConnector(ssl=tls),headers={'Origin':ORIGINS[0]},
            timeout=aiohttp.ClientTimeout(total=25)))
        async def post(path,**kw):
            async with client.post(ORIGINS[0]+'/'+path+'/'+room,allow_redirects=False,**kw) as r:
                return r.status,await r.read()
        require((await post('turn'))[0]==503,'Intake open before signer')
        signer=None
        try:
            signer=await start(kit,run,1)
            require(feed()['entries']==original,'Changed history')
            await interrupt(signer,kit,run,post)
            signer=None
            for h in (1,3):
                prefix=feed()['entries']
                require(len(prefix)==h and feed()['closed'],'Invalid recovery floor')
                subprocess_check(kit,'verify')
                signer=await start(kit,run,h)
                require(feed()['entries']==prefix and not feed()['pending'],'Changed prefix')
                print('RECOVERED',h)
                if h==1:
                    visitor=await payments(post,feed,pair,spool)
                else:
                    await visitor()
                (spool/'PAUSE').touch(exist_ok=False)
                require((await post('turn'))[0]==503,'Pause failure')
                current,signer=signer,None
                await stop(kit,current)
                require(feed()['closed'] and not feed()['pending'],'Failed to close')
                if h==1:
                    (spool/'PAUSE').unlink()
            pair.update()
            require(pair.a.chain.height==pair.b.chain.height==4 and pair.a.floor()==pair.b.floor(),
                    'Final proof mismatch')
            (run/'floor.json').write_text(json.dumps(pair.a.floor()))
            print('PASS three sealed successor sessions',pair.a.floor()['link'])
        finally:
            if signer is not None and signer.poll() is None:
                (spool/'PAUSE').touch()
                await stop(kit,signer)

if __name__=='__main__':
    asyncio.run(main(*map(Path,sys.argv[1:])))
