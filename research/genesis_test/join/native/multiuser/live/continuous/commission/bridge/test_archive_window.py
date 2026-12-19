"""Window checks in temporary local databases. Never connect to a public endpoint."""
import asyncio
from contextlib import closing
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import archive_window as w


class Window(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db=Path(tmp.name)/'quota'
        self.args=self.db,'observer.invalid','https://montrealai.github.io'
        w.ro.inventory(self.db,w.approved(),36,36*w.ro.MAX)

    def test_deadline(self):
        with patch.object(w,'stamp',return_value=('boot',500)):
            self.assertFalse(w.allowed(*self.args))
            w.arm(*self.args)
            self.assertTrue(w.allowed(*self.args))
            self.assertFalse(w.allowed(self.db,'other.invalid',self.args[2]))
            self.assertFalse(w.allowed(self.db,self.args[1],'https://other.invalid'))
        for boot,offset,ok in [('boot',-1,False),('boot',1799999999999,True),
                               ('boot',1800000000000,False),('changed',1,False)]:
            with patch.object(w,'stamp',return_value=(boot,500+offset)):
                self.assertEqual(w.allowed(*self.args),ok)

    def test_stop_is_final(self):
        w.arm(*self.args)
        w.stop(self.db)
        with self.assertRaises(sqlite3.OperationalError):
            w.arm(*self.args)
        w.ro.enable(self.db,True)
        self.assertFalse(w.allowed(*self.args))

    def test_wrong_inventory(self):
        with closing(w.ro.connect(self.db)) as db,db:
            db.execute("update approved set cid='other' where cid=?",(w.approved()[0],))
        with self.assertRaises(ValueError):w.arm(*self.args)

    def test_wrong_limit(self):
        with closing(w.ro.connect(self.db)) as db,db:
            db.execute('update quota set remaining=37')
        with self.assertRaises(ValueError):w.arm(*self.args)

    async def test_idle_expiry(self):
        w.arm(*self.args)
        closed=asyncio.Event()
        async def close():
            closed.set()
        boot,now=w.stamp()
        with patch.object(w,'stamp',return_value=(boot,now+w.DURATION_NS)):
            await asyncio.wait_for(w.cutoff(*self.args,close),2)
        self.assertTrue(closed.is_set())
        self.assertFalse(w.allowed(*self.args))

    def test_missing_state(self):
        w.arm(*self.args)
        self.db.unlink()
        self.assertFalse(w.allowed(*self.args))


if __name__=='__main__':
    unittest.main()
