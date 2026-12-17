import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from headroom import screen, MINIMUM


class Memory(unittest.TestCase):
    def setUp(self):
        d = TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.p = Path(d.name)
        (self.p/'self').mkdir()
        (self.p/'self/cgroup').write_text('0::/slice/unit\n')
        (self.p/'meminfo').write_text('MemAvailable: 8500000 kB\n')
        self.g = self.p/'groups/slice/unit'
        self.g.mkdir(parents=True)
        for g in [self.g,self.g.parent]:
            (g/'memory.current').write_text('2048')
            (g/'memory.events').write_text('oom 0\noom_kill 0\n')
            for name in ['memory.high','memory.max']:
                (g/name).write_text('max')

    def run_check(self):
        return screen(self.p,self.p/'groups')['start']

    def test_limits(self):
        for group in [self.g,self.g.parent]:
            for name in ['memory.high','memory.max']:
                (group/name).write_text(str(MINIMUM+2048))
                self.assertTrue(self.run_check())
                (group/name).write_text(str(MINIMUM+2047))
                self.assertFalse(self.run_check())
                (group/name).write_text('max')

    def test_physical(self):
        (self.p/'meminfo').write_text('MemAvailable: 2646496 kB\n')
        self.assertFalse(self.run_check())

    def test_oom(self):
        (self.g/'memory.events').write_text('oom 1\noom_kill 0\n')
        with self.assertRaises(ValueError):
            self.run_check()

    def test_missing(self):
        (self.g/'memory.current').unlink()
        with self.assertRaises(OSError):
            self.run_check()

    def test_container(self):
        (self.p/'self/cgroup').write_text('0::/\n')
        self.assertTrue(screen(self.p,self.g)['start'])

    def test_escape(self):
        (self.p/'self/cgroup').write_text('0::/../unit\n')
        with self.assertRaises(ValueError):
            self.run_check()
