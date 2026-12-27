import unittest,tempfile
from fresh_h45_cellular import load_address,route_pin,sha256,Path,json

class TestCell(unittest.TestCase):
    def test_private_record(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"cellular.json"
            p.write_bytes(json.dumps(dict(observed_at=20,source="9.9.9.9",port=443),
                sort_keys=True,separators=(",",":")).encode())
            p.chmod(0o600)
            h=sha256(b"9.9.9.9").hexdigest()
            args=(d,h,10,30)
            self.assertEqual(len(route_pin(*args,"a"*64,"8.8.8.8")),64)
            self.assertRaises(ValueError,route_pin,*args,"a"*64,"9.9.9.9")
            for bad in [(d,"0"*64,10,30),(d,h,21,30),(d,h,10,19)]:
                self.assertRaises(ValueError,load_address,*bad)
            p.chmod(0o644)
            self.assertRaises(ValueError,load_address,*args)
            p.rename(p.with_suffix(".old"))
            p.symlink_to(p.with_suffix(".old"))
            self.assertRaises(OSError,load_address,*args)
