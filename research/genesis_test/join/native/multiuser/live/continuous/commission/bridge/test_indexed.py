"""Cold receiver. Exact h13 public archive, no keys or network."""
import json,lzma,sys,tempfile,unittest
from pathlib import Path
from hashlib import sha256
from aiohttp import web
from aiohttp.test_utils import make_mocked_request
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'single_host'),str(HERE.parents[2]),str(HERE.parents[1])]
from proofs import Archive, PARTS, cid, raw
from indexed import Replica

class Test(unittest.IsolatedAsyncioTestCase):
    async def test_cold(self):
        fixture=HERE.parent/'sustain/evidence'
        data=(fixture/'height13.json.xz').read_bytes()
        self.assertEqual(sha256(data).hexdigest(),'af22dbbeb7f5eb6313809d8054d4ae56aa14f5a68b898c8b4b52eb2f50673af7')
        docs=json.loads(lzma.decompress(data))
        rows=json.loads((fixture/'height13.json').read_bytes())['blocks']
        fetch=lambda k:json.loads(docs[k])
        m=fetch(rows[-1]['root'])
        profile=fetch(m['profile'])
        cp=fetch(m['checkpoints'][0])
        pins=dict(chain=profile['chain'],pin=profile['pin'],height=1,cid=rows[0]['root'],
                  tip=cp['statement']['block_id'],head=sha256(raw(cp)).hexdigest())
        with tempfile.TemporaryDirectory() as tmp:
            def open_copy(n,floor=None):
                return Archive(Path(tmp)/n,profile,pins,floor,budget=64<<20)
            a,b=open_copy('a'),open_copy('b')
            stream=Replica(b)
            for h in range(1,14):
                a.append(raw({p:fetch(m[p][h-1]) for p in PARTS}))
                blocks=a.objects(h)
                b.receive(next(iter(blocks)),blocks.__getitem__)
                stream.advance()
                self.assertEqual(stream.height,h)
                self.assertEqual(stream.locate(rows[h-1]['txid'])['height'],h)
                if h < 13:
                    with self.assertRaises(KeyError):
                        stream.locate(rows[h]['txid'])
            floor=a.floor()
            a.close()
            a.path.unlink()
            b.close()
            with self.assertRaises(ValueError):
                open_copy('b',dict(floor,height=12))
            b=open_copy('b',floor)
            try:
                replica=Replica(b)
                async def absent(req):
                    raise web.HTTPNotFound()
                async def get(path):
                    return await replica.middleware()(make_mocked_request('GET',path),absent)
                for row in rows:
                    found=json.loads((await get('/receipt/'+row['txid'])).body)
                    self.assertEqual(found['height'],row['height'])
                    self.assertEqual(found['id'],row['txid'])
                    self.assertEqual(found['chain'],profile['chain'])
                    self.assertEqual(replica.read(found['cid']),b.objects(row['height'])[found['cid']])
                tx=rows[3]['txid']
                info=json.loads((await get('/receipt/'+tx)).body)
                self.assertEqual(info['height'],4)
                self.assertEqual(info['chain'],profile['chain'])
                self.assertEqual(replica.read(info['cid']),b.objects(4)[info['cid']])
                for h in range(1,14):
                    for k,v in b.objects(h).items():
                        self.assertEqual((await get('/ipfs/'+k+'?format=raw')).body,v)
                for path in ('/receipt/'+'0'*64,'/receipt/invalid','/receipt/'+tx+'?q=1'):
                    with self.assertRaises(web.HTTPNotFound):
                        await get(path)
                self.assertEqual(replica.read(pins['cid']),docs[pins['cid']].encode())
                self.assertEqual(replica.read(b.profile_id),raw(profile))
                with b.db:
                    b.db.execute('update proofs set data=? where h=4',(b'{}',))
                with self.assertRaises((ValueError,KeyError)):
                    replica.locate(tx)
            finally:
                b.close()

if __name__=='__main__':
    unittest.main()

