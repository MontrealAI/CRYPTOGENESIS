from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import pinned_replay as replay


class Snapshot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = next(p for p in Path(__file__).resolve().parents
                        if (p / "cryptogenesis/archive.py").is_file())
        cls.raw = Path(__file__).with_name("archive-v1.reference").read_bytes()

    def test_pinned_reader_only(self):
        generated = replay.reader(self.raw, "a"*64, 400, 5)
        self.assertEqual(generated.split(b"SNAPSHOT_HEIGHT =")[0].rstrip(),
                         self.raw.split(b"def verify_archive(")[0].rstrip())
        self.assertIn(b"ledger.commit(item)", generated)
        self.assertIn(b"observe_state(ledger, item)", generated)
        self.assertIn(b"stream.readline(MAX_BYTES + 2)", generated)
        self.assertIn(b"ledger.tip != expected_tip", generated)

    def test_refuse_bad_limits(self):
        for size, height in [(0,1), (12,0), (10,9), (3,True), (2**63,1), (4.0,1)]:
            with self.assertRaises(ValueError):
                replay.reader(self.raw,"a"*64,size,height)

    def test_bad_digest(self):
        for digest in ("0"*64, "x"*64, "a"*63, None, "';print(0)"):
            with self.assertRaises(ValueError):
                replay.reader(self.raw,digest,10,1)

    def test_bad_source(self):
        with self.assertRaises(ValueError):
            replay.reader(self.raw+b"\n","a"*64,10,1)

    def test_destination_must_be_fresh(self):
        with TemporaryDirectory() as dest:
            root = Path(dest)
            package = root/"cryptogenesis"
            package.mkdir()
            for module in ("__init__", "ledger", "history_renewal"):
                (package/(module+".py")).write_bytes((self.root/"cryptogenesis"/(module+".py")).read_bytes())
            (package/"archive.py").write_bytes(self.raw)
            target = root/"existing"
            target.mkdir()
            with self.assertRaises(FileExistsError):
                replay.build(root, target, "a"*64, 10, 1)
            self.assertFalse(list(target.iterdir()))
