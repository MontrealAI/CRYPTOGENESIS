"""Private synthetic checks. No socket or network required."""
import concurrent.futures
from contextlib import closing
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import entry_meter as m
from entry_meter import window as w


class StaticBudget(unittest.TestCase):
    def setUp(self):
        root=tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.db=Path(root.name)/'state'
        w.ro.inventory(self.db,w.approved(),36,36*w.ro.MAX)
        m.prepare(self.db,{'/':b'app'})
        w.arm(self.db,'observer.invalid','https://app.invalid')

    def totals(self):
        with closing(w.ro.connect(self.db)) as c:
            return c.execute('select static_budget.remaining,reads,quota.remaining from static_budget,quota').fetchone()

    def test_changed(self):
        for path,payload in [('/',b'App'),('/missing',b'app')]:
            with self.assertRaises(ValueError):m.reserve(self.db,path,payload)
        self.assertEqual(self.totals(),(m.LIMIT,0,36))

    def test_stop(self):
        m.reserve(self.db,'/',b'app')
        w.stop(self.db)
        with self.assertRaises(ValueError):m.reserve(self.db,'/',b'app')
        self.assertEqual(self.totals(),(m.LIMIT-3,1,36))

    def test_parallel(self):
        with closing(w.ro.connect(self.db)) as c,c:
            c.execute('update static_budget set remaining=10')
        def read(_):
            try:m.reserve(self.db,'/',b'app')
            except ValueError:return 0
            return 1
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(sum(pool.map(read,range(12))),3)
        self.assertEqual(self.totals(),(1,3,36))
        with self.assertRaises(sqlite3.OperationalError):m.prepare(self.db,{'/':b'app'})
        self.assertEqual(self.totals(),(1,3,36))

    def test_disk(self):
        with patch.object(m,'STORAGE',2),self.assertRaises(ValueError):
            m.prepare(self.db,{'/':b'app'})


if __name__=='__main__':unittest.main()
