import base64
import json
from pathlib import Path
import tempfile
import unittest

from aiohttp import web
from aiohttp.test_utils import make_mocked_request
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from edge import Directory, LIMIT, Window, policy, raw
from preflight import check_assets


class Preview(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.directory = Directory({'pins':{'cid':'first','chain':'fixture'}})
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.out = Path(temp.name)/'out'
        self.out.mkdir()
        self.feed = self.out/'feed'
        self.rows = [{'height':1, 'cid':'first'}]
        self.save()
        self.protect = policy(self.directory,self.out)

    def save(self, pending=None):
        self.feed.write_bytes(raw(dict(entries=self.rows,pending=pending)))

    async def call(self, record=None):
        route = '/turn/' if record is None else '/submit/'
        req = make_mocked_request('POST',route+self.directory.room,headers={'Content-Type':'application/json'})
        req._read_bytes = b'' if record is None else raw(record)
        async def next_handler(req):
            return web.Response(status=204)
        try:
            return (await self.protect(req,next_handler)).status
        except web.HTTPException as error:
            return error.status

    async def test_window(self):
        clock = Window(2,10)
        self.assertEqual([clock.allow(t) for t in (0,1,9,10,10,11)],[True,True,False,True,False,True])
        self.assertEqual([await self.call() for _ in range(33)],[204]*32+[429])

    async def test_hold(self):
        marker = self.out.parent/'PAUSE'
        marker.touch()
        self.assertEqual(await self.call(),503)
        marker.unlink()
        self.save('unresolved')
        self.assertEqual(await self.call(),429)
        self.save()
        self.assertEqual(await self.call(),204)
        self.feed.unlink()
        self.assertEqual(await self.call(),503)

    async def test_limit_survives_process(self):
        self.rows.extend({'height':n} for n in range(2,LIMIT+1))
        self.save()
        for _ in range(2):
            self.protect=policy(self.directory,self.out)
            self.assertEqual(await self.call(),503)

    async def test_scope(self):
        p = dict(amount=100,fee=14)
        b = dict(actor='sponsor',chain_id='fixture',kind='sponsor_account',payload=p)
        packet = dict(key='request',item={'body':b})
        self.assertEqual(await self.call(packet),204)
        for amount in (100.0,True,101,0):
            p['amount']=amount
            self.assertEqual(await self.call(packet),403)
        p.update(amount=1,fee=9)
        b.update(actor='guest-test',kind='transfer')
        packet.update(key='intent')
        self.assertEqual(await self.call(packet),204)
        for key,value in [('chain_id','different'),('kind','compute'),('kind','replace_validator')]:
            self.assertEqual(await self.call(dict(packet,item=dict(body={**b,key:value}))),403)

    def test_directory(self):
        d=self.directory
        first=d.routes(1000)
        self.assertEqual(first,d.routes(30999))
        later=json.loads(d.routes(121001))
        pub=Ed25519PublicKey.from_public_bytes(base64.b64decode(json.loads(d.trust)['key']))
        pub.verify(base64.b64decode(later['signature']),raw(later['body']))
        self.assertEqual(later['body']['version'],2)
        self.assertEqual(later['body']['room'],d.room)
        with self.assertRaises(ValueError):
            d.routes(1)

    def test_missing_and_wrong_index(self):
        with self.assertRaises(ValueError):
            check_assets(self.out)
        (self.out/'SHA256SUMS').write_bytes(b'0'*343)
        with self.assertRaises(ValueError):
            check_assets(self.out)
