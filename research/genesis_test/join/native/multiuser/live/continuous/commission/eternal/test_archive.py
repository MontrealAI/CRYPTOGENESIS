import hashlib
import lzma
from pathlib import Path
import tempfile
import unittest

from archive import Archive, HERE, json, raw, sqlite3
from capacity import Capacity


class Continuity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        buf = (HERE.parents[2]/'mesh/beacon/evidence/h11.json.xz').read_bytes()
        if hashlib.sha256(buf).hexdigest() != 'b76a2c72b78f316bb7a757aaaf0a5a5a21f2891833805738d070bb4f60e15974':
            raise ValueError('Wrong fixture')
        cls.data = json.loads(lzma.decompress(buf))

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def db(self, name, floor=None, budget=16 << 20):
        instance = Archive(self.root/name, self.data['profile'], self.data['pins'], floor, budget=budget)
        self.addCleanup(instance.close)
        return instance

    def test_sqlite_full_then_resume(self):
        a = self.db('one', budget=len(raw(self.data['profile']))+131072)
        row = raw(self.data['rows'][0])
        with self.assertRaisesRegex(sqlite3.OperationalError, 'full'):
            a.append(row)
        self.assertIsNone(a.floor())
        a.close()
        b = self.db('one')
        b.append(row)
        self.assertEqual(b.legacy_root(), self.data['pins']['cid'])

    def test_linked_recovery(self):
        a, b = self.db('one'), self.db('two')
        gate = Capacity(self.root, reserve=1, sponsor_floor=1)
        for row in self.data['rows']:
            a.append(raw(row))
        with self.assertRaises(ValueError):
            gate.refresh(a, b)
        with self.assertRaises(ValueError):
            list(a.after(0, 17))
        self.assertEqual(len(list(a.after(2))), 4)
        for h in range(1, 12):
            objects = a.objects(h)
            key = next(iter(objects))
            if h == 1:
                with self.assertRaises(ValueError):
                    b.receive(key, lambda _: b'{}')
            b.receive(key, objects.__getitem__)
            with self.assertRaises(ValueError):
                b.receive(key, objects.__getitem__)
        gate.refresh(a, b)
        self.assertEqual(a.floor(), b.floor())
        floor = a.floor()
        a.close()
        (self.root/'one').unlink()
        b.close()
        with self.assertRaises(ValueError):
            self.db('two', dict(floor, height=10))
        recovered = self.db('two', floor)
        self.assertEqual(recovered.floor(), floor)
        with recovered.db:
            recovered.db.execute("update proofs set tx='changed' where h=1")
        recovered.close()
        with self.assertRaises(ValueError):
            self.db('two', floor)

    def test_binding(self):
        import sys
        sys.path.insert(0, str(HERE.parents[1]/'single_host'))
        from private_service import Binding, enroll
        from edge import Directory, digest
        from capacity import RehearsalBinding
        session = dict(pins=self.data['pins'], purpose='continuous-test',
                       providers=['https://localhost:8765'], relays=['https://localhost:8765'])
        room = Directory(session).room
        pin = enroll(self.root, session, room, 12)
        original = Binding(self.root, self.root, pin)
        a, b = self.db('one'), self.db('two')
        for target in (a,b):
            target.append(raw(self.data['rows'][0]))
        gate = Capacity(self.root, reserve=1, sponsor_floor=0)
        candidate = RehearsalBinding(original, gate, a, b, a.floor())
        self.assertEqual(digest(candidate.open(session).trust), pin)
        self.assertIsNone(candidate.ceiling)
        self.assertEqual(original.ceiling, 12)
        rows = [dict(chain=a.chain.chain_id, height=1, cid=a.pins['cid'])]
        self.assertTrue(gate.allows(rows, False))
        b.reserve = 1 << 60
        self.assertFalse(gate.allows(rows, False))
        b.reserve = 1
        self.assertFalse(gate.allows(rows, False))
        gate.refresh(a, b)
        self.assertTrue(gate.allows(rows, False))
        b.path.unlink()
        self.assertFalse(gate.allows(rows, False))
        b.path.touch()
        self.assertFalse(gate.allows(rows, False))
        with self.assertRaises(ValueError):
            gate.refresh(a,b)
        a.append(raw(self.data['rows'][1]))
        with self.assertRaises(ValueError):
            candidate.open(session)
