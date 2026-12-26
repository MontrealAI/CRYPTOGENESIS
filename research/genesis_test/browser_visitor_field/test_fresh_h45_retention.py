from unittest import TestCase
from tempfile import TemporaryDirectory
from pathlib import Path
from fresh_h45_retention import retain,SEATS
from cryptogenesis import wallet


class Recovery(TestCase):
    def test_interrupted_acceptance(self):
        data=dict(height=4,ids=['fixture'],tip='fixture',checkpoint={},receipts=[{}])
        with TemporaryDirectory() as d:
            hashes=[retain(Path(d),'grant',seat,data,8192) for seat in SEATS[:2]]
            self.assertEqual(len(set(hashes)),2)
            saved={p:p.read_bytes() for p in Path(d).iterdir()}
            self.assertEqual(len(saved),2)
            self.assertTrue(all(p.stat().st_mode&0o777==0o600 for p in saved))
            with self.assertRaises((ValueError,FileExistsError)):
                retain(Path(d),'grant',SEATS[0],dict(data,tip='changed'),8192)
            self.assertEqual(saved,{p:p.read_bytes() for p in Path(d).iterdir()})
            for p in saved:
                self.assertEqual(wallet._read_regular(p,private=True)['tip'],'fixture')
