"""Offline metadata and capacity checks. No service or authority started."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import sys
import unittest

from bind import HERE, NEW, bind, verify
from capacity import available, GIB, report, MINIMUM
from prepare import build, corrected, digest


BASE_APP=None


class Checks(unittest.TestCase):
    def test_reproducible(self):
        if BASE_APP is None:
            self.skipTest("Supply the exact two-front input directory")
        with TemporaryDirectory() as t:
            a=Path(t)/'one'
            b=Path(t)/'two'
            for app in (a,b):
                build(BASE_APP,app)
                verify(app)
                self.assertEqual((app/'FRONTS.json').read_bytes(),(HERE/'evidence/FRONTS.json').read_bytes())
                self.assertEqual(digest((app/'FRONTS.json').read_bytes()),NEW)
            changed=[p for p in json.loads((a/'FRONTS.json').read_bytes())['files']
                     if (BASE_APP/p).read_bytes()!=(a/p).read_bytes()]
            self.assertEqual(changed,['web/phone.js'])
            pins=bind(a,Path(t)/'controls')
            self.assertEqual(pins,json.loads((HERE/'evidence/bound.json').read_bytes()))
            (b/'web/phone.js').write_bytes(b'changed')
            with self.assertRaises(ValueError):
                verify(b)
            with self.assertRaises(ValueError):
                verify(BASE_APP)
            with self.assertRaises(ValueError):
                corrected(b'changed')

    def test_group_limits(self):
        self.assertEqual(available(7000000,[('max',0),('4294967296',GIB)]),3145728)
        self.assertEqual(available(7000000,[('1024',4096)]),0)
        self.assertEqual(available(7000000,[('1024',0),('4096',0)]),1)

    def test_boundaries(self):
        for phase,limit in MINIMUM.items():
            for diff in (-1,0,1):
                data=report(dict(free_bytes=8*GIB+diff),dict(free_bytes=8*GIB-120+diff),limit+diff,120)
                self.assertEqual(data['trial_shortfall_kib'][phase],max(0,-diff))
                self.assertEqual(data['initial_free_shortfall_bytes'],max(0,-diff))
                self.assertEqual(data['filesystem_growth_bytes_per_hour'],3600)

    def test_harnesses(self):
        if BASE_APP is None:
            self.skipTest("Supply the exact two-front input directory")
        for name,path in [('two_front_claims',BASE_APP/'runner.sh'),
                          ('sequential_gap',HERE.parent/'fronts/gap/continue.sh'),
                          ('integration1',BASE_APP/'test.sh')]:
            self.assertIn(str(MINIMUM[name]),path.read_text())


if __name__=='__main__':
    BASE_APP=Path(sys.argv.pop(1))
    unittest.main()
