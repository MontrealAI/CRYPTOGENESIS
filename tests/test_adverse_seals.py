"""Tests for bounded, immutable segment access, including a cross-part pair index."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts/scale_test"))
from adverse_seals import Pages, digest, proofs


class SegmentAccess(TestCase):
    def setUp(self):
        root=TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.folder=Path(root.name)
        a,b=[c*proofs.PAIR_BYTES for c in (b"a",b"b")]
        refs=bytes.fromhex(digest(a)+digest(b))
        table=[(digest(a),a),(digest(b),b),("page-index/"+digest(refs),refs)]
        raw=b"".join(data for _,data in table)
        width=len(a)+5
        for i,n in enumerate(range(0,len(raw),width)):
            (self.folder/f"{i:06}.bin").write_bytes(raw[n:n+width])
        self.data=dict(stored=len(raw),target_bytes=width,objects=[[k,len(d)] for k,d in table],unavailable=[])
        self.pair=a
        self.page=a+b

    def test_stream(self):
        r=Pages(self.folder,self.data)
        for data in (self.pair,self.page):
            self.assertEqual(r.page(digest(data),len(data)),data)
            self.assertRaises(ValueError,r.page,digest(data),len(data)-1)

    def test_changed_pair(self):
        r=Pages(self.folder,self.data)
        with (self.folder/"000000.bin").open("r+b") as f:
            f.write(b"X")
        self.assertRaises(ValueError,r.page,digest(self.page),len(self.page))

    def test_truncation(self):
        (self.folder/"000002.bin").write_bytes(b"")
        self.assertRaises(ValueError,Pages,self.folder,self.data)

    def test_incomplete(self):
        self.data["unavailable"]=[[digest(self.pair),len(self.pair)]]
        self.assertRaises(ValueError,Pages,self.folder,self.data)
