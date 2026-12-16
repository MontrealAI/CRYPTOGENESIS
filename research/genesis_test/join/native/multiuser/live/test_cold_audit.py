"""Run with a keyless preflight object directory, no validator processes."""
import json
import os
from pathlib import Path
import tempfile
import unittest

from cold_audit import audit, cid, match, raw, restore, script_rows
from endurance import LOAD
from exercise import SHOW, PILOT


class Audit(unittest.TestCase):
    def test_tracks(self):
        self.assertEqual((len(LOAD), len(SHOW), len(PILOT)), (22, 20, 11))
        self.assertNotEqual(LOAD[:20], SHOW)
        with self.assertRaises(ValueError):
            match(SHOW, [None] * 19)

    def test_visitor_is_separate(self):
        def event(h, actor, action):
            return dict(height=h, actor=actor, action=action, tx=str(h), root='proof'+str(h))
        events = [event(1, 'governance', 'compute'), event(2, 'guest-1', 'transfer'),
                  event(3, 'alice', 'transfer')]
        index = [dict(ids=[e['tx']], cid=e['root'], height=e['height'], track=t)
                 for e, t in zip(events, ('bootstrap', 'visitor', 'show'), strict=True)]
        self.assertEqual(script_rows(events, 'show', index), events[2:])
        for key, wrong in [('ids', ['2']), ('height', 2), ('cid', 'proof2'), ('track', 'visitor')]:
            changed = [*index[:2], {**index[2], key: wrong}]
            with self.assertRaises(ValueError):
                script_rows(events, 'show', changed)

    def test_changed_or_missing_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            key = cid(raw({}))
            with self.assertRaises(FileNotFoundError):
                restore(folder, key, key)
            (folder / key).write_bytes(raw({'changed': True}))
            with self.assertRaisesRegex(ValueError, 'object hash'):
                restore(folder, key, key)

    @unittest.skipUnless(os.environ.get('PILOT_OBJECTS'), 'requires retained pilot CID objects')
    def test_sealed_pilot(self):
        folder = Path(os.environ['PILOT_OBJECTS'])
        first = 'bafkreihzb7kixoemrytfqrhqft2xuuo5d35ymrjgsahjembhrmca3je5cm'
        last = 'bafkreih5ieqj4itwawt4nda7zbc3ztegyjvfgxbtc66txqbe3vx74pwm2m'
        with self.assertRaisesRegex(ValueError, 'wrong bootstrap'):
            restore(folder, last, last)
        report = audit(folder, first, last, 'pilot')
        self.assertEqual((report['objects'], report['fees'], report['escrow']), (49, 47, 0))
        self.assertEqual([e['escrow'] for e in report['events']], [0]*4 + [40]*6 + [0]*2)
        self.assertEqual(len(report['replayRefusals']), 2)
        with self.assertRaisesRegex(ValueError, 'script count'):
            match(SHOW, report['events'][1:])


if __name__ == '__main__':
    unittest.main()
