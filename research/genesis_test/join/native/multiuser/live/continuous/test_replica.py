from pathlib import Path
import tempfile
import unittest

from aiohttp import web
from aiohttp.test_utils import TestServer,TestClient
from gateway import gateway,cid,raw
from replica import add_replica


class Replica(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path=Path(folder.name)
        self.out=path/'out'
        self.out.mkdir()
        (path/'client').mkdir()
        (self.out/'pins').write_bytes(raw(dict(cid=cid(b'first'),chain='T')))
        provider=web.Application()
        self.data=b'proof'
        self.key=cid(self.data)
        self.calls=[]
        async def respond(req):
            self.calls.append(req.path_qs)
            return web.Response(body=self.data)
        provider.router.add_route('*','/{name:.*}',respond)
        store=TestServer(provider)
        await store.start_server()
        self.addAsyncCleanup(store.close)
        app=add_replica(gateway(path/'client',path,'http://127.0.0.1:8764'),store.port)
        self.client=TestClient(TestServer(app),headers={'Host':'127.0.0.1:8764'})
        await self.client.start_server()
        self.addAsyncCleanup(self.client.close)

    async def test_keyless_read_only(self):
        for url in ('/current','/session/other','/ipfs/invalid'):
            await self.client.get(url)
        await self.client.post('/submit/none')
        self.assertEqual(self.calls,[])
        r=await self.client.get('/ipfs/'+self.key)
        self.assertEqual(await r.read(),self.data)
        self.assertEqual(self.calls,['/ipfs/'+self.key+'?format=raw'])
        self.assertEqual(r.headers['Cache-Control'],'no-store')
        self.assertEqual(r.headers['X-Test-Source'],'replica')

    async def test_corruption_and_recovery(self):
        url='/ipfs/'+self.key
        path=self.out/self.key
        path.write_bytes(b'wrong')
        self.assertEqual(await (await self.client.get(url)).read(),b'proof')
        for bad in (b'wrong',bytes(1048577)):
            self.data=bad
            self.assertEqual((await self.client.get(url)).status,409)
        path.write_bytes(b'proof')
        self.calls.clear()
        self.assertEqual(await (await self.client.get(url)).read(),b'proof')
        self.assertEqual(self.calls,[])
