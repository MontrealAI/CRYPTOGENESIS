import asyncio,json,sys
from pathlib import Path
from aiohttp.test_utils import TestClient, TestServer
from node import node
from gateway import descriptor,sha,raw
async def test():
    origin='http://127.0.0.1:8860'
    src=Path(sys.argv[1])
    spool=Path('spool')
    out=spool/'out'
    out.mkdir(parents=True)
    (spool/'in').mkdir()
    pins=json.loads((src.parent/'h13.json').read_bytes())['pins']
    room=sha(descriptor(pins,origin))
    (out/'pins').write_bytes(raw(pins))
    for role,r in [({},room),({'spool':spool},'0'*64)]:
        try: node(origin,r,**role)
        except ValueError: pass
        else: raise AssertionError('unexpected role or network')
    async with TestClient(TestServer(node(origin,room,spool=spool,mirror=src))) as client:
        assert (await client.get('/session/'+room)).status==200
        key=pins['cid']
        path='/ipfs/'+key
        assert await (await client.get(path)).read()==(src/key).read_bytes()
        assert (await client.get(path,headers={'Origin':'https://wrong.invalid'})).status==403
        assert (await client.post('/submit/'+room,json={},headers={'Origin':origin})).status==400
        assert not list((spool/'in').iterdir())
    print('Gateway role selection, network pin, session, raw proof, origin and malformed intake PASS')
asyncio.run(test())
