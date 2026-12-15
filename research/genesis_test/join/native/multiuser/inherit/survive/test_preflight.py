"""No external connections. Never use this synthetic plan for an actual trial."""
import asyncio,tempfile,time,json,hashlib
from pathlib import Path
from aiohttp import web
from history_test import serve
from preflight import inspect_entry,placement,require,identity,read
from kit import build


async def test(root):
    files=build(root)
    app=web.Application()
    async def serve_file(req):
        name=req.match_info['name'] or 'index.html'
        if name not in files and name not in ['chain.json','session.json']:
            raise web.HTTPNotFound()
        return web.FileResponse(root/name)
    app.router.add_get('/v/{scope}/{name:.*}',serve_file)
    app.router.add_get('/proof/{name:.*}',serve_file)
    app.router.add_get('/{name:chain.json}',serve_file)
    runner,base=await serve(app)
    try:
        now=int(time.time()*1000)
        trial=read('mesh.json')
        first=trial['blocks'][0]
        pins={k:first[k] for k in ['head','tip','cid','chain','height']}
        pins['pin']=trial['policy']
        cfg=dict(pins=pins,relays=[base],providers=[base],expiry=now+3600000,
           source='e555d866a85fbebf918fcf0761ec62bbf0dba388',launch='pq-only-valueless-v1',rounds='standard-dual-pq-rounds-v2')
        (root/'chain.json').write_text(json.dumps(dict(pins=pins,providers=[base])))
        (root/'session.json').write_text(json.dumps(cfg))
        scope=hashlib.sha256((root/'session.json').read_bytes()).hexdigest()
        services=dict(validators={'seat-'+n:[n] for n in 'abcd'},
            witnesses={'witness-'+n:[n] for n in '123'},entry={base:['e']},ipfs={base:['i']},
            sponsor={'sponsor':['s']},relays={base:['r']})
        plan=dict(scope=scope,origin='d',services=services,entry=base+'/v/'+scope+'/',pins=pins,
            build=identity(files),startMs=now+600000,endMs=now+2400000,checkpointExpiryMs=now+3500000)
        print(await inspect_entry(plan,local=True))
        for k in services:
            changed=json.loads(json.dumps(services))
            for v in changed[k].values():
                v.append('d')
            try:
                placement(changed,'d')
            except ValueError as e:
                require(str(e)=='lost '+k,'wrong error')
            else:
                raise ValueError('dependency not caught')
        for plan2 in [dict(plan,services=dict(services,witnesses={**services['witnesses'],'witness-1':['d']})),
                      dict(plan,endMs=now+5400000),dict(plan,pins=dict(pins,head='wrong')),
                      dict(plan,services=dict(services,validators={**services['validators'],'seat-c':['c','d']}))]:
            try:
                await inspect_entry(plan2,local=True)
            except ValueError:
                continue
            raise ValueError('expected hold')
        (root/'phone.js').write_text('changed')
        try:
            await inspect_entry(plan,local=True)
        except ValueError as e:
            require(str(e)=='asset changed phone.js','incorrect refusal')
        else:
            raise ValueError('missed different app')
        print('11 synthetic holds passed')
    finally:
        await runner.cleanup()


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        asyncio.run(test(Path(tmp)))
