"""Local HTTP acceptance. No signer or financial capability."""
import json
from pathlib import Path
import socket
import tempfile
import time
import unittest

from aiohttp import web, ClientSession
from gateway import gateway, cid, raw, sha


class Gateway(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)
        self.out=self.path/'out'
        self.out.mkdir()
        (self.path/'in').mkdir()
        client=self.path/'client'
        client.mkdir()
        self.pins=dict(chain='TEST',cid=cid(b'first'))
        (self.out/'pins').write_bytes(raw(self.pins))
        self.entries=[dict(chain='TEST',cid=cid(b'first'),ids=[],requests=[])]
        self.publish()
        sock=socket.socket()
        sock.bind(('127.0.0.1',0))
        self.origin='http://127.0.0.1:'+str(sock.getsockname()[1])
        runner=web.AppRunner(gateway(client,self.path,self.origin,10),access_log=None)
        await runner.setup()
        await web.SockSite(runner,sock).start()
        self.addAsyncCleanup(runner.cleanup)
        self.client=ClientSession(self.origin)
        self.addAsyncCleanup(self.client.close)
        self.room=(await self.get('/current'))['room']
        self.url='/feed/'+self.room

    async def get(self,path):
        async with self.client.get(path) as r:
            self.assertEqual(r.status,200)
            return await r.json()

    def publish(self,**kw):
        now=int(time.time()*1000)
        feed=dict(entries=self.entries,beat=now,until=now+3600000,online=3,closed=False,pending=None)
        feed.update(kw)
        (self.out/'feed').write_bytes(raw(feed))

    async def submit(self):
        item={'body':{'amount':7}}
        async with self.client.post('/submit/'+self.room,headers={'Origin':self.origin},
              json=dict(id=sha(raw(item)),key='intent',item=item)) as response:
            return response.status

    async def test_identity_outlives_lease(self):
        session=await self.get('/session/'+self.room)
        self.assertNotIn('expiry',session)
        self.assertEqual(sha(raw(session)),self.room)
        first=await self.get(self.url)
        self.assertLessEqual(first['until']-int(time.time()*1000),10000)
        self.entries.extend([dict(chain='TEST',cid=cid(str(i).encode()),ids=[],requests=[]) for i in range(128)])
        self.publish()
        f=await self.get(self.url)
        self.assertFalse(f['closed'])
        self.assertEqual(len(f['entries']),129)
        self.assertEqual((await self.get('/current'))['room'],self.room)

    async def test_below_quorum_expiry_and_recovery(self):
        for condition in [dict(online=2),dict(until=0),dict(closed=True),dict(beat=0)]:
            self.publish(**condition)
            f=await self.get(self.url)
            self.assertTrue(f['closed'])
            self.assertEqual(f['entries'],self.entries)
            self.assertEqual(await self.submit(),503)
        self.publish()
        self.assertFalse((await self.get(self.url))['closed'])

    async def test_mailbox_capacity_and_duplicate(self):
        self.assertEqual(await self.submit(),200)
        self.assertEqual(await self.submit(),429)
        offer=self.path/'in/offer'
        rec=json.loads(offer.read_bytes())
        offer.unlink()
        self.entries[-1]['ids'].append(rec['id'])
        self.publish()
        self.assertEqual(await self.submit(),200)
        self.assertFalse(offer.exists())

    async def test_wrong_chain(self):
        self.entries[0]['chain']='OTHER'
        self.publish()
        self.assertEqual((await self.client.get(self.url)).status,409)

    async def test_proof_stays_readable_while_closed(self):
        self.publish(closed=True)
        key=cid(b'proof')
        (self.out/key).write_bytes(b'proof')
        self.assertEqual(await (await self.client.get('/ipfs/'+key)).read(),b'proof')
        (self.out/key).write_bytes(b'changed')
        self.assertEqual((await self.client.get('/ipfs/'+key)).status,409)

    async def test_stale_feed_can_extend_read_only(self):
        newer=self.entries+[dict(chain='TEST',cid=cid(b'next'),ids=[],requests=[])]
        path=self.out/'certified'
        path.write_bytes(raw(dict(entries=newer,closed=False,online=3)))
        self.assertEqual((await self.get(self.url))['entries'],self.entries)
        self.publish(beat=0)
        data=await self.get(self.url)
        self.assertEqual(data['entries'],newer)
        self.assertTrue(data['closed'])
        self.assertIsNone(data['renewal'])
        self.assertEqual(await self.submit(),503)
        newer[0]=dict(newer[0],chain='OTHER')
        path.write_bytes(raw(dict(entries=newer)))
        self.assertEqual((await self.get(self.url))['entries'],self.entries)
