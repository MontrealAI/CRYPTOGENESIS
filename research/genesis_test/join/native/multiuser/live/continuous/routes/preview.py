"""Local bilingual reader for the saved seven-block proof. No writable route."""
import asyncio
import json
import lzma
from pathlib import Path
import tempfile
import webbrowser
import sys
from aiohttp import web
from directory import trust, signed, Ed25519PrivateKey
from exercise import sha, raw, cid
from node import node

HERE=Path(__file__).resolve().parent


async def preview(folder):
    origin='http://127.0.0.1:8860'
    one,two=['http://127.0.0.1:'+str(n) for n in (8861,8862)]
    info=json.loads((HERE/'evidence/room7.json').read_bytes())
    data=json.loads(lzma.decompress((HERE/'evidence/room7.json.xz').read_bytes()))
    if data['pins']!=info['pins'] or data['root']!=info['root']:
        raise ValueError('Wrong proof bundle')
    for key,value in data['blocks'].items():
        if key!=cid(value.encode()):
            raise ValueError('Incorrect CID')
        (folder/key).write_text(value)
    # A throwaway transport key signs only local routes. It has no ledger role.
    private=Ed25519PrivateKey.generate()
    anchor=trust(info['pins'],origin,[one,two],private.public_key().public_bytes_raw())
    room=sha(raw(json.loads(anchor)['session']))
    path=folder/'routes.json'
    path.write_bytes(signed(anchor,private,dict(gateways=[one,two],proofs=[one,two],signals=[]),
                            1,7,info['root'],lifetime=21600))
    del private
    async def root(req):
        return web.FileResponse(HERE/'client/index.html')
    async def file(req):
        return web.Response(body=anchor)
    app=web.Application()
    app.router.add_get('/',root)
    app.router.add_get('/trust.json',file)
    app.router.add_static('/',HERE/'client')
    active=[]
    try:
        for base in (one,two,origin):
            service=app if base==origin else node(origin,room,mirror=folder,directory=path)
            runner=web.AppRunner(service,access_log=None)
            await runner.setup()
            active.append(runner)
            await web.TCPSite(runner,'127.0.0.1',int(base.rsplit(':',1)[1])).start()
        print('Private replay only · Lecture privée · TEST')
        for event in info['payments']:
            url=origin+'/?net='+sha(anchor)+'#receipt/'+room+'/'+event['root']+'/'+event['id']
            print('#'+str(event['height']),url,flush=True)
        if '--no-open' not in sys.argv:
            webbrowser.open(url)
        await asyncio.Event().wait()
    finally:
        for runner in active:
            await runner.cleanup()


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as work:
        try:
            asyncio.run(preview(Path(work)))
        except KeyboardInterrupt:
            pass
