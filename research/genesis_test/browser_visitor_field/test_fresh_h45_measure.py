import unittest,json
from fresh_h45_measure import frame,inspect_bytes,h


class TestMeasure(unittest.TestCase):
    def test_closed_build(self):
        files={k:k.encode() for k in ['index.html','fr.html','verify.js','wallet.mjs',
                                     'entrance.mjs',*map(str,range(17))]}
        raw=json.dumps(dict(files={k:h(v) for k,v in files.items()},guidedEndsAt=50)).encode()
        wire=frame(raw,files)
        self.assertEqual(inspect_bytes(wire,50),h(raw))
        for bad,stop in ((wire,51),(wire[:-1],50),(wire+b'x',50),(wire[:-1]+b'!',50)):
            self.assertRaises(ValueError,inspect_bytes,bad,stop)
        self.assertRaises(ValueError,frame,raw,dict(files,extra=b'x'))
