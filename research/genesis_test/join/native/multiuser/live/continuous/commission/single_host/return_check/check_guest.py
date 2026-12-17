"""Run with the published Debian TEST kit. No systemd, service, network or signing activity."""
from copy import deepcopy
import importlib.util
import json
import lzma
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
import guest


class Return(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.audit = staticmethod(guest.bind(Path(sys.argv[1]).resolve(), ROOT/'overlap/audit.py'))
        from gateway import descriptor
        beacon = ROOT/'mesh/beacon'
        spec = importlib.util.spec_from_file_location('archive', beacon/'audit.py')
        archive = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(archive)
        data = (beacon/'evidence/h11.json.xz').read_bytes()
        assert guest.digest(data) == 'b76a2c72b78f316bb7a757aaaf0a5a5a21f2891833805738d070bb4f60e15974'
        doc = json.loads(lzma.decompress(data))
        cls.graph, refs = archive.object_graph(doc)
        cls.room = guest.digest(descriptor(doc['pins'], 'https://localhost:8765'))
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.out = Path(tmp.name)
        for key, data in cls.graph.items():
            (cls.out/key).write_bytes(data)
        (cls.out/'pins').write_bytes(archive.raw(doc['pins']))
        cls.rows = []
        for h, (row, ref) in enumerate(zip(doc['rows'], refs, strict=True), 1):
            tx, = row['seals']['native_block']['body']['transactions']
            cls.rows.append(dict(height=h, cid=ref[0], chain=doc['pins']['chain'],
                                 ids=[guest.digest(archive.raw(tx))]))
        cls.records = []
        for i, n in enumerate([9, 9, 10, 10, 11]):
            cls.feed(cls.rows[:n])
            cls.events = guest.replay(cls.out, cls.room, cls.audit)
            identity = ('a'*64, ['b'*64, 'c'*64]) if not i else ('d'*64, ['e'*64, 'f'*64])
            rec = guest.observe(cls.room, guest.STEPS[i], cls.events, identity)
            rec.update(time_ns=(1700000000 + i*100 + (86400 if i >= 3 else 0))*10**9,
                       uptime_ns=(1 + i*100 + (86400 if i >= 3 else 0))*10**9)
            cls.records.append(rec)
        cls.original = cls.rows[8]['ids'][0]

    @classmethod
    def feed(cls, rows, pending=None):
        (cls.out/'feed').write_text(json.dumps(dict(entries=rows, pending=pending)))

    def test_unit_state(self):
        def fake(cmd, **kwargs):
            if cmd[0].endswith('/timedatectl'):
                return 'yes'
            invocation = 'd' if 'signer' in cmd[2] else 'e'
            return ('ActiveState=active\nSubState=running\nUnitFileState='
                    + enabled + '\nInvocationID=' + invocation*32)

        with patch('subprocess.check_output', side_effect=fake), patch.object(Path, 'read_text', return_value='test'):
            enabled = 'enabled'
            first = guest.services(self.room)
            self.assertEqual(first, guest.services(self.room))
            self.assertNotEqual(first[1][0], first[1][1])
            enabled = 'disabled'
            with self.assertRaises(ValueError):
                guest.services(self.room)

    def test_native(self):
        result = guest.check(self.records, self.room, self.original, self.events)
        self.assertEqual(result['elapsed_seconds'], 86500)
        self.assertFalse(result['commissioned'] or result['spendable'] or result['independent_witness'])
        self.assertEqual([p['tx'] for p in result['payments']], [row['ids'][0] for row in self.rows[-3:]])

    def test_refusals(self):
        for i, key, value in [(1, 'boot', 'a'*64), (3, 'units', ['4'*64, 'f'*64]),
                              (3, 'time_ns', self.records[2]['time_ns']+100),
                              (4, 'uptime_ns', 5), (2, 'tx', '0'*64), (1, 'height', 10),
                              (3, 'root', self.records[0]['root']), (0, 'room', '0'*64)]:
            with self.subTest(i=i, key=key), self.assertRaises(ValueError):
                data = deepcopy(self.records)
                data[i][key] = value
                guest.check(data, self.room, self.original, self.events)
        other = self.events[:-1] + [(*self.events[-1][:3], 'other')]
        with self.assertRaises(ValueError):
            guest.check(self.records, self.room, self.original, other)

    def test_wrong_room_pending_and_changed_object(self):
        with self.assertRaises(ValueError):
            guest.replay(self.out, '0'*64, self.audit)
        self.feed(self.rows, pending='wait')
        try:
            with self.assertRaises(ValueError):
                guest.replay(self.out, self.room, self.audit)
        finally:
            self.feed(self.rows)
        key = self.rows[-1]['cid']
        (self.out/key).write_bytes(b'{}')
        try:
            with self.assertRaises(ValueError):
                guest.replay(self.out, self.room, self.audit)
        finally:
            (self.out/key).write_bytes(self.graph[key])


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0], '-v'])
