"""Independent refusal cases for offline distribution. Does not import the producer."""
from pathlib import Path
from tempfile import TemporaryDirectory
import io
import tarfile
import gzip
import unittest
from review import ROOT, orders, inspect_archive, references, review


class ArchiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = orders()
        cls.expected = {n:spec['files'][n] for n in spec['batches']['H05']}
        cls.good = {n:(ROOT/'public'/n).read_bytes() for n in cls.expected}
        cls.z, cls.g = references(cls.good)

    def test_standards(self):
        for raw in (self.z, self.g):
            self.assertEqual(inspect_archive(raw, self.expected), self.good)

    def test_price(self):
        with TemporaryDirectory() as temp:
            path = Path(temp)/'archive'
            path.write_bytes(self.g)
            self.assertEqual(review('H05',path)['status'], 'PASS')
            path.write_bytes(self.z)
            with self.assertRaisesRegex(ValueError,'ordinary baseline wins'):
                review('H05',path)

    def test_frozen_manifest(self):
        files = self.good.copy()
        original = files['genesis.json']
        for candidate in (bytes([original[0]^1])+original[1:], original[:-1]):
            files['genesis.json'] = candidate
            with self.assertRaises(ValueError):
                inspect_archive(references(files)[1],self.expected)
        del files['genesis.json']
        with self.assertRaises(ValueError):
            inspect_archive(references(files)[1],self.expected)

    def test_malformed(self):
        for raw in (self.g+self.g, self.g[:-1], b'not an archive'):
            with self.assertRaises(ValueError):
                inspect_archive(raw, self.expected)

    def test_extra_or_duplicate(self):
        for name in ('genesis.json','extra','../genesis.json'):
            out = io.BytesIO()
            with tarfile.open(fileobj=out, mode='w', format=tarfile.USTAR_FORMAT) as archive:
                for k,v in [*self.good.items(), (name,self.good['genesis.json'])]:
                    m = tarfile.TarInfo(k)
                    m.size = len(v)
                    archive.addfile(m,io.BytesIO(v))
            with self.assertRaises(ValueError):
                inspect_archive(gzip.compress(out.getvalue()), self.expected)


if __name__ == '__main__':
    unittest.main()
