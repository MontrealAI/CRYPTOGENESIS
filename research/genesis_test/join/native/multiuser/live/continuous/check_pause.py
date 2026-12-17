"""Read the real paused projection through a separately started loopback HTTPS relay."""
import asyncio,json,ssl,sys
from pathlib import Path
from aiohttp import ClientSession,TCPConnector
from exercise import cid,raw,sha
from work_trial import ORIGIN


async def check(home,room):
    ssl_context=ssl.create_default_context(cafile=str(home/'test.pem'))
    async with ClientSession(ORIGIN,connector=TCPConnector(ssl=ssl_context)) as http:
        async with asyncio.timeout(180):
            while True:
                async with http.get('/feed/'+room) as r:
                    data=await r.json()
                if data['online']==2:
                    break
                await asyncio.sleep(.2)
        assert data['closed'] and len(data['entries'])==6
        item={'body':{}}
        async with http.post('/submit/'+room,headers={'Origin':ORIGIN},
                json=dict(item=item,id=sha(raw(item)),key='intent')) as r:
            assert r.status==503
        async def read(key):
            async with http.get('/ipfs/'+key) as r:
                body=await r.read()
                assert r.status==200 and cid(body)==key
                return json.loads(body)
        root=data['entries'][-1]['cid']
        manifest=await read(root)
        receipt=manifest['receipts'][-1]
        await read(receipt)
        print('Two online, submission 503, block 6 receipt readable',receipt)


if __name__=='__main__':
    if not __debug__:
        raise ValueError('Assertions required')
    asyncio.run(check(Path(sys.argv[1]),sys.argv[2]))
