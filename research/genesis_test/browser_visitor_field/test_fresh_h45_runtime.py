import tempfile,unittest
from pathlib import Path
from fresh_h45_runtime import private_copy


class Runtime(unittest.TestCase):
    def test_owner_only(self):
        with tempfile.TemporaryDirectory() as p:
            d=Path(p)
            with private_copy(d,b'{}') as f:
                self.assertEqual(f.read_bytes(),b'{}')
                self.assertEqual(f.stat().st_mode&0o777,0o400)
                with self.assertRaises(FileExistsError):
                    with private_copy(d,b'new'):pass
            self.assertFalse(f.exists())

    def test_exception(self):
        with tempfile.TemporaryDirectory() as p:
            d=Path(p)
            with self.assertRaises(TimeoutError):
                with private_copy(d,b'{}') as f:raise TimeoutError()
            self.assertFalse(f.exists())
            d.chmod(0o750)
            with self.assertRaises(ValueError):
                with private_copy(d,b'{}'):pass
