"""Compare the opt-in TEST publisher against the same archived h11 proofs."""
import asyncio
import copy
from hashlib import sha256
import json
import lzma
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import AsyncMock

from service import Exchange, consume, extension, identical, raw, cid, rebuild, sha, write

PARTS=('seals','checkpoints','receipts')
FIXTURE=Path(__file__).resolve().parent.parent/'continuous/mesh/beacon/evidence/h11.json.xz'


def saved(fixture, h):
    doc=dict(fixture['profile'],**{k:[r[k] for r in fixture['rows'][:h]] for k in PARTS})
    m=dict(schema='join-native-history-1',profile=cid(raw(fixture['profile'])),
           **{k:[cid(raw(b)) for b in doc[k]] for k in PARTS})
    return dict(doc=doc,pins=fixture['pins'],root=cid(raw(m)),manifest=m,
                states=[dict(tip=doc['checkpoints'][-1]['statement']['block_id'])])


class Incremental(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        packed=FIXTURE.read_bytes()
        assert sha256(packed).hexdigest()=='b76a2c72b78f316bb7a757aaaf0a5a5a21f2891833805738d070bb4f60e15974'
        cls.fixture=json.loads(lzma.decompress(packed))

    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)/'private'
        self.folder.mkdir(mode=0o700)
        spool=Path(tmp.name)/'spool'
        (spool/'out').mkdir(parents=True)
        (spool/'in').mkdir()
        self.ex=Exchange(spool,self.folder,write)

    def prime(self,n):
        base=saved(self.fixture,n)
        _,_,proofs=rebuild(base)
        write(self.folder/'reader.json',raw(dict(root=base['root'],pins=base['pins'],blocks=proofs)))
        self.ex.certified(base)
        return base,proofs

    def test_extension(self):
        prior,retained=self.prime(1)
        for h in range(2,12):
            updated=saved(self.fixture,h)
            _,cp,delta=rebuild(updated,prior=prior)
            self.assertEqual(len(delta),4)
            self.ex.append(updated,delta)
            retained.update(delta)
            self.assertEqual(cp['cid'],self.ex.entries[-1]['cid'])
            closed=json.loads((self.ex.out/'certified').read_bytes())
            self.assertEqual((closed['closed'],closed['online'],closed['renewal']),(True,0,None))
            prior=updated
        # Original replay and the original projection must yield identical public bytes.
        _,_,full=rebuild(prior)
        self.assertEqual(full,retained)
        for k,v in full.items():
            self.assertEqual((self.ex.out/k).read_bytes(),v.encode())
        write(self.folder/'reader.json',raw(dict(root=prior['root'],pins=prior['pins'],blocks=full)))
        cold=Exchange(self.ex.path,self.folder,write)
        cold.project(prior)
        self.assertEqual(self.ex.entries,cold.entries)

    def test_interruption(self):
        prior,_=self.prime(10)
        updated=saved(self.fixture,11)
        _,_,proofs=rebuild(updated,prior=prior)
        old=(self.ex.out/'certified').read_bytes()
        def stop(path,data):
            if path.name=='certified':
                raise OSError('interruption')
            write(path,data)
        self.ex.write=stop
        with self.assertRaises(OSError):
            self.ex.append(updated,proofs)
        self.assertEqual(self.ex.head,prior['root'])
        self.assertEqual((self.ex.out/'certified').read_bytes(),old)
        self.ex.write=write
        self.ex.append(updated,proofs)
        self.assertEqual(self.ex.head,updated['root'])
        with self.assertRaises(ValueError):
            self.ex.append(updated,proofs)

    def test_refuse_changes(self):
        self.assertFalse(identical({'x':[True]},{'x':[1]}))
        prior,_=self.prime(10)
        updated=saved(self.fixture,11)
        _,_,proofs=rebuild(updated,prior=prior)
        for field in (*PARTS,'policy'):
            altered=copy.deepcopy(updated['doc'])
            if field=='policy':
                altered[field]={}
            else:
                altered[field][0]={}
            with self.assertRaises(ValueError):
                extension(prior,altered,11,updated['pins'])
        with self.assertRaises(ValueError):
            self.ex.append(updated,dict(proofs,extra='non-public'))
        key=next(iter(proofs))
        with self.assertRaises(ValueError):
            self.ex.append(updated,{**proofs,key:'changed'})
        (self.ex.out/key).write_bytes(b'changed')
        with self.assertRaises(ValueError):
            self.ex.append(updated,proofs)
        self.assertEqual(self.ex.head,prior['root'])

    def test_recorded_intake(self):
        # Exercise actual intake on a recorded transfer, without contacting a signer.
        prior,blocks=self.prime(10)
        updated=saved(self.fixture,11)
        item,=updated['doc']['seals'][-1]['native_block']['body']['transactions']
        tx=sha(raw(item))
        record=dict(id=tx,key='intent',item=item)
        response=dict(height=11,cid=updated['root'],ids=[tx])
        page=AsyncMock()
        page.evaluate.side_effect=[item,response,raw(updated).decode()]
        snapshot=(self.folder/'reader.json').read_bytes()
        log=[]
        def publish(path,data):
            if path.name=='response':
                answer=json.loads(data)
                log.append((answer['status'],self.ex.head))
            write(path,data)
        for first in [True,False]:
            write(self.folder/'inbox',raw(record))
            result=asyncio.run(consume(page,prior,self.folder,{},blocks,rebuild,publish,append=self.ex.append))
            self.assertEqual(result,first)
            self.assertEqual(page.evaluate.await_count,3)
        self.assertEqual((self.folder/'reader.json').read_bytes(),snapshot)
        self.assertEqual(log,[('pending',saved(self.fixture,10)['root']),
                              ('verified',updated['root']),('verified',updated['root'])])
        self.assertEqual(blocks,rebuild(updated)[2])

    def test_restart_repairs_only_damaged_projected_copies(self):
        saved,blocks=self.prime(2)
        first,second=saved['manifest']['receipts']
        original={k:(self.ex.out/k).stat().st_ino for k in blocks}
        def boot():
            cold=Exchange(self.ex.path,self.folder,write)
            cold.project(saved)
            return cold
        def proof(k):
            return self.ex.out/k
        proof(first).write_bytes(blocks[first][:-1].encode())
        proof(second).write_bytes(b'!' + blocks[second].encode()[1:])
        self.assertEqual(boot().head,saved['root'])
        for k,b in blocks.items():
            self.assertEqual(proof(k).read_bytes(),b.encode())
            if k not in (first,second):
                self.assertEqual(proof(k).stat().st_ino,original[k])
        proof(first).unlink()
        proof(second).chmod(0o600)
        boot()
        self.assertEqual(proof(first).read_bytes(),blocks[first].encode())
        self.assertEqual(proof(second).stat().st_mode&0o777,0o640)
        proof(first).unlink()
        proof(first).symlink_to(proof(second))
        with self.assertRaisesRegex(ValueError,'projected proof'):
            boot()

    def test_restart_repair_must_finish_before_head(self):
        saved,blocks=self.prime(2)
        key=saved['manifest']['checkpoints'][0]
        (self.ex.out/key).write_bytes(b'')
        def fail(path,data):
            if path.name==key:
                raise OSError('interrupted repair')
            write(path,data)
        cold=Exchange(self.ex.path,self.folder,fail)
        old=(self.ex.out/'certified').read_bytes()
        with self.assertRaisesRegex(OSError,'interrupted repair'):
            cold.certified(saved)
        self.assertIsNone(cold.head)
        self.assertIsNone(cold.pulse)
        self.assertEqual((self.ex.out/'certified').read_bytes(),old)
        cold.write=write
        cold.certified(saved)
        self.assertEqual((self.ex.out/key).read_bytes(),blocks[key].encode())
