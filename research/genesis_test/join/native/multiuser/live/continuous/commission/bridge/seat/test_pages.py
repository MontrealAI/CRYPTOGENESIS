import sys, unittest, tempfile, lzma, hashlib, json
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[1])]
from eternal.archive import Archive, raw
from pages import page

class Pages(unittest.TestCase):
    def test_budget_and_restart(self):
        buf=(HERE.parents[2]/'mesh/beacon/evidence/h11.json.xz').read_bytes()
        self.assertEqual(hashlib.sha256(buf).hexdigest(),'b76a2c72b78f316bb7a757aaaf0a5a5a21f2891833805738d070bb4f60e15974')
        data=json.loads(lzma.decompress(buf))
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        def db(name,floor=None):
            a=Archive(Path(tmp.name)/name,data['profile'],data['pins'],floor,budget=64<<20)
            self.addCleanup(a.close)
            return a
        a,b=db('donor'),db('stage')
        for row in data['rows']:
            a.append(raw(row))
        floor=a.floor()
        with self.assertRaises(ValueError):
            page(a,b,floor,max_bytes=1)
        self.assertIsNone(b.floor())
        with self.assertRaises(ValueError):
            page(a,b,dict(floor,height=1))
        with self.assertRaises(ValueError):
            page(a,a,floor)
        size=sum(map(len,a.objects(1).values()))
        self.assertEqual(page(a,b,floor,max_bytes=size),dict(bytes=size,blocks=1,complete=False))
        prefix=b.floor()
        b.close()
        b=db('stage',prefix)
        while b.floor()!=floor:
            result=page(a,b,floor,max_blocks=2)
            self.assertIn(result['blocks'],(1,2))
            self.assertLessEqual(result['bytes'],8<<20)
        self.assertEqual(page(a,b,floor),dict(bytes=0,blocks=0,complete=True))
        self.assertEqual(a.legacy_root(),b.legacy_root())

if __name__=='__main__':
    unittest.main()
