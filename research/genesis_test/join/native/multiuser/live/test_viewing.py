"""Controller clock and capacity checks. Never start a real room."""
import unittest
from types import SimpleNamespace
from host import start_hold


class Window(unittest.TestCase):
    def setUp(self):
        self.link = SimpleNamespace(until=2**52, checkpoint_expiry=1201001,
                                    entries=[None] * 20)

    def test_full_interval(self):
        self.assertIsNone(start_hold(self.link, 1, 20, 20, 4))
        self.assertTrue(start_hold(self.link, 1.001, 20, 20, 4))
        self.assertTrue(start_hold(self.link, 1202, 20, 20, 4))
        self.assertTrue(start_hold(self.link, 1, 0, 20, 4))

    def test_session_expiry_even_with_current_checkpoint(self):
        self.link.until = 500000
        self.assertTrue(start_hold(self.link, 1, 20, 20, 4))

    def test_room_capacity_and_controller_health(self):
        self.assertTrue(start_hold(self.link, 1, 20, 20, 2))
        self.link.entries.append(None)
        self.assertTrue(start_hold(self.link, 1, 20, 20, 4))


class Incremental(unittest.TestCase):
    def test_append_and_reject_new_prefix(self):
        from host import append_history, cid, raw
        objects = {}

        def put(value):
            key = cid(raw(value))
            objects[key] = raw(value).decode()
            return key

        manifest = dict(profile=put(dict(chain='trial')), seals=[], receipts=[], checkpoints=[])
        history, entries = {}, []
        for h in range(2):
            for k in ('seals', 'receipts', 'checkpoints'):
                manifest[k].append(put([k, h]))
            record = dict(cid=put(manifest), chain='trial')
            append_history(history, entries, record, objects)
            entries.append(record)
        self.assertEqual(history['receipts'], [['receipts', 0], ['receipts', 1]])
        manifest['profile'] = put(dict(chain='other'))
        with self.assertRaisesRegex(ValueError, 'prefix'):
            append_history(history, entries, dict(cid=put(manifest), chain='trial'), objects)
        self.assertEqual(len(history['seals']), 2)
