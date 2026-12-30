"""Read-only public regression tests. No signing and no private documents."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

sys.path.insert(0,str(Path(__file__).resolve().parent))
import installed as t


class Boundaries(unittest.TestCase):
    def test_legacy_kits(self):
        folder = Path(__file__).resolve().parents[2]/'docs/test-y/downloads'
        for role in t.PACKAGES:
            with self.subTest(role=role), TemporaryDirectory() as d:
                root = Path(d)
                site, report = t.install(root,folder,role)
                self.assertEqual(t.WHEEL,report['wheel_sha256'])
                if role=='NODE':
                    self.assertEqual(report['legacy_register'],
                                     dict(clause_count=158,schedule_count=10,accepted_full_clauses=0))
                f = site/'cryptogenesis/founder_authority.py'
                original = t.checked(f,t.FOUNDER)
                revised = t.contain(site)
                self.assertNotEqual(t.FOUNDER,revised)
                self.assertIn('INDEPENDENT_MANDATE_ADMISSION_UNAVAILABLE',f.read_text())
                with self.assertRaises(ValueError):
                    t.contain(site)
                with ZipFile(next(root.glob('*.whl'))) as archive:
                    self.assertEqual(archive.read('cryptogenesis/founder_authority.py'),original)

    def test_reject_stale_source(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            (root/'R3.13-source-commitments.json').write_text('{"edition":"8.8.8-R3.13"}')
            with self.assertRaisesRegex(ValueError, 'wrong bytes'):
                t.source_register(root)

    def test_wrong_package(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            (root/'SOVEREIGN-NODE-RC9-531461ada348-TEST.zip').write_bytes(b'not the pinned package')
            with self.assertRaisesRegex(ValueError, 'wrong bytes'):
                t.install(root,root,'NODE')


if __name__=='__main__':
    unittest.main()
