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

    async def test_wrapped_policy(self):
        with self.assertRaises(ValueError):
            policy(self.directory, self.out, float('inf'))
        with self.assertRaises(ValueError):
            policy(self.directory, self.out, float('nan'), managed=True)
        self.protect = policy(self.directory, self.out, float('inf'), managed=True)
        self.rows.extend({'height':h} for h in range(2, 34))
        self.save()
        self.assertEqual(await self.call(), 204)
        self.save('pending')
        self.assertEqual(await self.call(), 429)
        self.save()
        (self.out.parent/'PAUSE').touch()
        self.assertEqual(await self.call(), 503)

    async def test_managed_capacity(self):
        class Budget:
            ready = False

            def allows(self, rows, grant):
                return self.ready and not grant and rows[-1]['height'] == 33000

        budget = Budget()
        with self.assertRaises(ValueError):
            policy(self.directory, self.out, None, managed=True)
        with self.assertRaises(ValueError):
            policy(self.directory, self.out, 12, managed=True, capacity=budget)
        self.protect = policy(self.directory, self.out, None, managed=True, capacity=budget)
        self.rows.extend({'height':h} for h in range(2, 33001))
        self.save()
        self.assertEqual(await self.call(),503)
        budget.ready = True
        self.assertEqual(await self.call(),204)
        body = dict(actor='sponsor',chain_id='fixture',kind='sponsor_account',payload=dict(amount=100,fee=14))
        self.assertEqual(await self.call(dict(key='request',item={'body':body})),503)
        body.update(actor='guest-test',kind='transfer',payload=dict(amount=1,fee=9))
        self.assertEqual(await self.call(dict(key='intent',item={'body':body})),204)
        (self.out.parent/'PAUSE').touch()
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


class Persistent(unittest.TestCase):
    def setUp(self):
        from private_service import enroll
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.session = dict(pins={'chain':'fixture','cid':'first'},purpose='continuous-test',
                       providers=['https://localhost:8765'],relays=['https://localhost:8765'])
        self.room = Directory(self.session).room
        self.pin = enroll(self.base,self.session,self.room,12)

    def test_reopen(self):
        from private_service import Binding, enroll
        def reopen():
            return Binding(self.base,self.base,self.pin).open(self.session)
        first = reopen()
        second = reopen()
        self.assertEqual(first.trust,second.trust)
        self.assertLess(first.version,second.version)
        with self.assertRaises(FileExistsError):
            enroll(self.base,self.session,self.room,12)
        with self.assertRaises(ValueError):
            Binding(self.base,self.base,'0'*64).open(self.session)
        with self.assertRaises(ValueError):
            Binding(self.base,self.base,self.pin).open(dict(self.session,pins=dict(chain='other',cid='second')))

    def test_missing_key(self):
        from private_service import Binding
        key = self.base/'directory/route'
        key.unlink()
        with self.assertRaises(FileNotFoundError):
            Binding(self.base,self.base,self.pin).open(self.session)
        self.assertFalse(key.exists())

    def test_clock_and_partial_write(self):
        from private_service import Binding
        d = Binding(self.base,self.base,self.pin).open(self.session)
        with self.assertRaises(ValueError):
            d.routes(d.issued-1)
        (self.base/'directory/next').touch()
        with self.assertRaises(FileExistsError):
            d.routes(d.issued+31000)
        with self.assertRaises(ValueError):
            d.routes(d.issued+35000)
