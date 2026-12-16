import asyncio, json, os, tempfile, time, unittest
from pathlib import Path
from unittest.mock import patch
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from relay import ORIGIN, Turn, install, overlay


class TestTurn(unittest.TestCase):
    def test_abandoned(self):
        gate=Turn()
        old=gate.reserve()
        with self.assertRaises(web.HTTPTooManyRequests):gate.reserve()
        gate.until=time.monotonic()-1
        new=gate.reserve()
        self.assertFalse(gate.matches(old))
        self.assertTrue(gate.matches(new))

    def test_build(self):
        client=Path(os.environ['KIT'])/'client'
        scripts=overlay(client)
        self.assertIn('Last verified block',scripts['/phone.js'])
        self.assertIn('Vérifier un reçu',scripts['/watch.js'])
        self.assertIn('X-TEST-Turn',scripts['/network.js'])
        with tempfile.TemporaryDirectory() as d:
            (Path(d)/'phone.js').write_text('different')
            with self.assertRaisesRegex(ValueError,'Unexpected website'):overlay(Path(d))


class Gate(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root=Path(d.name)
        (self.root/'in').mkdir()
        self.out=self.root/'out'
        self.out.mkdir()
        self.data=dict(closed=False,online=3,beat=int(time.time()*1000),renewal='a',
                       entries=[{'cid':'a'}],until=int(time.time()*1000)+90000)
        self.save()
        active=patch('gateway.publisher_present',return_value=True)
        self.present=active.start()
        self.addCleanup(active.stop)
        app=web.Application()
        async def submit(req):return web.Response(status=201)
        app.router.add_post('/submit/test',submit)
        install(app,self.root,'test',{})
        self.http=TestClient(TestServer(app))
        await self.http.start_server()
        self.addAsyncCleanup(self.http.close)
    def save(self):
        (self.out/'feed').write_text(json.dumps(self.data))
    async def ask(self,token=''):
        return await self.http.post('/turn/test',headers={'Origin':ORIGIN,'X-TEST-Turn':token})
    async def send(self,token,kind):
        return await self.http.post('/submit/test',headers={'Origin':ORIGIN,'X-TEST-Turn':token},
                                    json={'key':'intent','item':{'body':{'kind':kind}}})

    async def test_single_use(self):
        replies=await asyncio.gather(*[self.ask() for _ in range(5)])
        self.assertEqual(sorted(r.status for r in replies),[200,429,429,429,429])
        token=(await next(r for r in replies if r.status==200).json())['turn']
        self.assertEqual((await self.send(token,'compute')).status,403)
        self.assertEqual((await self.send(token,'transfer')).status,201)
        self.assertEqual((await self.send(token,'transfer')).status,409)

    async def test_not_ready(self):
        for delta in ({'closed':True},{'online':2},{'beat':0},{'until':0},{'renewal':None}):
            with self.subTest(delta=delta),patch.dict(self.data,delta):
                self.save()
                self.assertEqual((await self.ask()).status,503)
        self.save()
        self.present.return_value=False
        self.assertEqual((await self.ask()).status,503)

    async def test_projection(self):
        path=self.out/'certified'
        path.write_text(json.dumps({'entries':self.data['entries']+[{'cid':'b'}]}))
        self.assertEqual((await self.ask()).status,429)
        path.write_text(json.dumps({'entries':[{'cid':'b'}]}))
        self.assertEqual((await self.ask()).status,503)
        path.unlink()
        (self.root/'in/offer').touch()
        self.assertEqual((await self.ask()).status,429)

    async def test_pending_pause(self):
        token=(await (await self.ask()).json())['turn']
        self.data['online']=0
        self.save()
        self.assertEqual((await self.send(token,'transfer')).status,503)
        self.assertEqual((await self.ask(token)).status,204)

if __name__=='__main__':unittest.main()
