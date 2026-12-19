"""Rehearse the combined admission boundary with only the pinned h13 proof export."""
import json
import lzma
import os
from pathlib import Path
import sys
import tempfile
import unittest

from aiohttp import web
from aiohttp.test_utils import make_mocked_request

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'sustain'),str(HERE.parent/'single_host'),
             str(HERE.parents[2]),str(HERE.parents[1])]
from capacity import Limits
from edge import Directory, raw, digest
from proofs import Pair, Archive
from compose import combined
from gateway import descriptor


class Boundary(unittest.IsolatedAsyncioTestCase):
    async def test_recovery(self):
        src=HERE.parent/'sustain/evidence'
        packed=(src/'height13.json.xz').read_bytes()
        self.assertEqual(digest(packed),'af22dbbeb7f5eb6313809d8054d4ae56aa14f5a68b898c8b4b52eb2f50673af7')
        graph=json.loads(lzma.decompress(packed))
        records=json.loads((src/'height13.json').read_bytes())['blocks']
        first=records[0]['root']
        m=json.loads(graph[first])
        profile=json.loads(graph[m['profile']])
        cp=json.loads(graph[m['checkpoints'][0]])
        pins=dict(height=1,cid=first,chain=profile['chain'],pin=profile['pin'],
                  head=digest(raw(cp)),tip=cp['statement']['block_id'])
        session=json.loads(descriptor(pins,'https://localhost:8765'))
        directory=Directory(session)
        rows=[dict(height=b['height'],cid=b['root'],chain=pins['chain']) for b in records]
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)
            out=base/'out'
            out.mkdir()
            for k,v in graph.items():
                (out/k).write_text(v)
            def feed(n,pending=None):
                (out/'feed').write_bytes(raw(dict(entries=rows[:n],pending=pending)))
            feed(5)
            pair=Pair(base/'proofs',out,pins)
            self.addCleanup(pair.close)
            limits=Limits(3,1000,256<<20,32<<20,1<<20,2048)
            guard=combined(directory,out,limits,pair)

            async def attempt(grant=False):
                body=dict(chain_id=pins['chain'],actor='sponsor' if grant else 'guest-test',
                          kind='sponsor_account' if grant else 'transfer',
                          payload=dict(amount=100 if grant else 1,fee=14 if grant else 9))
                req=make_mocked_request('POST','/submit/'+directory.room,headers={'Content-Type':'application/json'})
                req._read_bytes=raw(dict(key='request' if grant else 'intent',item=dict(body=body)))
                async def observe(request):
                    return web.Response(status=204)
                try:
                    return (await guard(req,observe)).status
                except web.HTTPException as exc:
                    return exc.status

            self.assertEqual(await attempt(True),204)
            feed(13)
            key=json.loads(graph[records[-1]['root']])['receipts'][-1]
            (out/key).unlink()
            self.assertEqual(await attempt(),503)
            self.assertEqual(pair.a.chain.height,12)
            (out/key).write_text(graph[key])
            self.assertEqual(await attempt(),204)
            self.assertEqual(pair.b.chain.height,13)
            self.assertEqual(await attempt(True),403)
            feed(12)
            self.assertEqual(await attempt(),503)
            feed(13,'pending')
            self.assertEqual(await attempt(),429)
            feed(13)
            self.assertEqual(await attempt(),204)
            expected=pair.a.floor()
            # Lose each side in turn. Rebuild from the survivor into a new
            # file and require an independent floor check before reopening.
            for lost, survivor in [('b','a'), ('a','b')]:
                old=getattr(pair,lost)
                source=getattr(pair,survivor)
                old.path.unlink()
                self.assertEqual(await attempt(),503)
                self.assertEqual(source.legacy_root(),rows[-1]['cid'])
                old.close()
                path=base/('replacement-'+lost)
                target=Archive(path,profile,pins,None,budget=256<<20)
                try:
                    for h in range(1,14):
                        chunk=source.objects(h)
                        target.receive(next(iter(chunk)),chunk.__getitem__)
                    self.assertEqual(target.floor(),expected)
                finally:
                    target.close()
                with self.assertRaises(ValueError):
                    Archive(path,profile,pins,dict(expected,height=12),budget=256<<20)
                setattr(pair,lost,Archive(path,profile,pins,expected,budget=256<<20))
                self.assertEqual(await attempt(),204)
            pair.b.path.unlink()
            self.assertEqual(await attempt(),503)
            self.assertEqual(pair.a.legacy_root(),rows[-1]['cid'])


if __name__=='__main__':
    unittest.main()
