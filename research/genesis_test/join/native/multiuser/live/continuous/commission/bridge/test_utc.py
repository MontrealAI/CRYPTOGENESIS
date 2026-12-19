"""Private TEST. Synthetic clocks, isolated quota, no listener."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import archive_window as w


class AbsoluteWindow(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.args=Path(tmp.name)/'quota','observer.invalid','https://montrealai.github.io'
        w.ro.inventory(self.args[0],w.approved(),36,36*w.ro.MAX)
        for target,key,value in [(w.time,'time_ns',1900),(w,'stamp',('boot',500))]:
            mock=patch.object(target,key,return_value=value)
            setattr(self,key,mock.start())
            self.addCleanup(mock.stop)

    def arm(self):
        w.arm(*self.args,utc_window=(1000,2000))

    def test_invalid_windows(self):
        for pair in [(1901,2001),(1000,1900),(1,w.DURATION_NS+2),(1.0,2000)]:
            with self.assertRaises(ValueError):
                w.arm(*self.args,utc_window=pair)
            self.assertFalse(w.allowed(*self.args))
        self.arm()

    def test_late_start(self):
        self.arm()
        self.stamp.return_value=('boot',599)
        self.time_ns.return_value=1999
        self.assertTrue(w.allowed(*self.args))
        self.stamp.return_value=('boot',600)
        self.assertFalse(w.allowed(*self.args))

    def test_wall_deadline(self):
        self.arm()
        self.time_ns.return_value=2000
        self.assertFalse(w.allowed(*self.args))

    def test_before_arm(self):
        self.arm()
        self.time_ns.return_value=1899
        self.assertFalse(w.allowed(*self.args))


if __name__=='__main__':
    unittest.main()
