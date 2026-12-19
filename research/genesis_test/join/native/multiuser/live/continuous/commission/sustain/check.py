"""After replay.py, exercise the relay against a throwaway copy of the certified history."""
import fcntl
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch
from aiohttp import web
from aiohttp.test_utils import make_mocked_request

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[1]),str(HERE.parents[2])]
from capacity import Capacity, Limits, link, raw, digest
from extend import extend
from private_service import enroll, Binding
from gateway import descriptor


def identity(source,blocks):
    read=lambda k:json.loads((source/k).read_bytes())
    root=blocks[0]['root']
    m=read(root)
    profile=read(m['profile'])
    cp=read(m['checkpoints'][0])
    pins=dict(height=1,cid=root,chain=profile['chain'],pin=profile['pin'],
              head=digest(raw(cp)),tip=cp['statement']['block_id'])
    return json.loads(descriptor(pins,'https://localhost:8765'))


class Trial(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.state=Path(temp.name)
        self.spool=self.state/'spool'
        self.out=self.spool/'out'
        shutil.copytree(SOURCE,self.out)
        (self.spool/'in').mkdir()
        (self.spool/'PAUSE').touch()
        (self.out/'publisher').touch()
        self.blocks=json.loads((HERE/'evidence/height13.json').read_bytes())['blocks']
        self.session=identity(self.out,self.blocks)
        pins=self.session['pins']
        (self.out/'pins').write_bytes(raw(pins))
        self.entries=[dict(height=b['height'],chain=pins['chain'],cid=b['root']) for b in self.blocks]
        self.room=digest(raw(self.session))
        (self.spool/'room').write_text(self.room+'\n')
        self.pin=enroll(self.state,self.session,self.room,12)
        self.path=self.state/'directory'
        self.args=(self.state,self.spool,self.room,self.entries[11]['cid'],12,32)
        self.limits=Limits(85,0,1,1,1048576,1024)
        self.feed()

    def feed(self,n=12,**changes):
        f=dict(entries=self.entries[:n],online=0,closed=True,pending=None)
        (self.out/'feed').write_bytes(raw({**f,**changes}))

    async def test_long_lab_policy_factory(self):
        from rehearse import managed_factory
        from edge import Directory
        make = managed_factory(self.spool, self.room, self.limits)
        directory = Directory(self.session)
        self.assertTrue(callable(make(directory, self.out, 12, managed=True, capacity=None)))
        for ceiling, managed, capacity in ((32,True,None), (12,False,None), (12,True,object())):
            with self.assertRaises(ValueError):
                make(directory, self.out, ceiling, managed=managed, capacity=capacity)

    async def test_ongoing_admission_only(self):
        from ongoing import ongoing
        from edge import Directory
        directory=Directory(self.session)
        with self.assertRaises(ValueError):
            ongoing(directory,self.out,self.limits,approved_room='0'*64)
        guard=ongoing(directory,self.out,self.limits,approved_room=self.room)
        async def turn():
            req=make_mocked_request('POST','/turn/'+self.room)
            async def accepted(_):
                return web.Response(status=204)
            return (await guard(req,accepted)).status
        with self.assertRaises(web.HTTPServiceUnavailable):
            await turn()
        (self.spool/'PAUSE').unlink()
        self.feed(13)
        self.assertEqual(await turn(),204)
        # Extend only the framing fixture. No certificate or native settlement is claimed.
        m=json.loads((self.out/self.entries[-1]['cid']).read_bytes())
        for h in range(14,66):
            for part in link.PARTS:
                m[part].append(m[part][-1])
            key=link.cid(raw(m))
            (self.out/key).write_bytes(raw(m))
            self.entries.append(dict(self.entries[-1],height=h,cid=key))
            if h in (32,33,65):
                self.feed(h)
                self.assertEqual(await turn(),204)
        self.feed(65,pending='unresolved')
        with self.assertRaises(web.HTTPTooManyRequests):
            await turn()
        self.feed(13)
        with self.assertRaises(web.HTTPServiceUnavailable):
            await turn()

    def test_stopped_change(self):
        self.assertFalse(extend(*self.args)['applied'])
        before={name:(self.path/name).read_bytes() for name in ['route','floor','policy']}
        self.assertTrue(extend(*self.args,apply=True)['applied'])
        for name in ('route','floor'):
            self.assertEqual((self.path/name).read_bytes(),before[name])
        self.assertEqual((self.path/'policy.before-12-32').read_bytes(),before['policy'])
        binding=Binding(self.state,self.spool,self.pin)
        self.assertEqual(binding.open(self.session).room,self.room)
        self.assertEqual(binding.ceiling,32)
        with self.assertRaises(ValueError):
            extend(*self.args)

    def test_no_boundary(self):
        for change in [dict(pending='one'),dict(closed=False),dict(online=3)]:
            self.feed(**change)
            with self.assertRaises(ValueError):
                extend(*self.args)
        self.feed()
        for i,replacement in [(2,'0'*64),(3,'bafkrei'+'a'*52),(4,9),(5,33),(5,12)]:
            args=list(self.args)
            args[i]=replacement
            with self.assertRaises(ValueError):
                extend(*args)
        with (self.out/'publisher').open('rb') as f:
            fcntl.flock(f,fcntl.LOCK_EX)
            with self.assertRaises(BlockingIOError):
                extend(*self.args)
        (self.spool/'in/offer').touch()
        with self.assertRaises(ValueError):
            extend(*self.args)
        (self.spool/'in/offer').unlink()
        (self.spool/'PAUSE').unlink()
        with self.assertRaises(FileNotFoundError):
            extend(*self.args)

    def test_interrupted(self):
        prior=(self.path/'policy').read_bytes()
        with patch('extend.os.replace',side_effect=OSError):
            with self.assertRaises(OSError):
                extend(*self.args,apply=True)
        self.assertEqual((self.path/'policy').read_bytes(),prior)
        with self.assertRaises(FileExistsError):
            extend(*self.args,apply=True)

    def test_budget_and_reopen(self):
        cap=Capacity(self.out,self.session,self.limits)
        self.feed(1)
        self.assertEqual(cap.inspect()['available'],85)
        self.feed(8)
        self.assertEqual(cap.inspect()['sponsor'],9457)
        self.assertEqual(cap.inspect()['available'],82)
        self.feed(13)
        self.assertEqual(cap.inspect(),Capacity(self.out,self.session,self.limits).inspect())
        self.feed(12)
        with self.assertRaises(ValueError):
            cap.inspect()

    async def test_selective_refusal(self):
        async def submit(key,limits):
            cap=Capacity(self.out,self.session,limits)
            req=make_mocked_request('POST','/submit/'+self.room,headers={'Content-Type':'application/json'})
            req._read_bytes=raw(dict(key=key))
            async def allow(_):
                return web.Response(status=204)
            return (await cap.guard(req,allow)).status
        for limits in [Limits(3,0,1,1,65536,1024), Limits(85,9457,1,1,65536,1024)]:
            with self.assertRaises(web.HTTPForbidden):
                await submit('request',limits)
            self.assertEqual(await submit('intent',limits),204)
        for limits in [Limits(85,0,2**60,1,65536,1024),Limits(85,0,1,1,100,90)]:
            with self.assertRaises(web.HTTPServiceUnavailable):
                await submit('intent',limits)


if __name__=='__main__':
    os.umask(0o077)
    SOURCE=Path(sys.argv.pop(1)).resolve()
    unittest.main()
