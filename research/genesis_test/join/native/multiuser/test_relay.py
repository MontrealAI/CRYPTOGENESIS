"""Transport-only regression tests. No synthetic finality checks."""
import unittest
from relay import Forwarder, frame_id


def message(n, key="request"):
    item = {"body": {"chain_id": "local", "n": n}}
    return {"key": key, "item": item, "id": frame_id(key, item)}


def notice(h, ids=(), requests=()):
    return dict(height=h, chain="local", pin="authority", cid=str(h), ids=list(ids), requests=list(requests))


class Queue(unittest.TestCase):
    def setUp(self):
        self.q = Forwarder(notice(1))

    def test_overlap(self):
        a, b, c = [message(index) for index in range(3)]
        self.assertEqual(len(self.q.batch([a, b, c, b], 5)), 3)
        self.q.notice(notice(2, requests=[a["id"]]))
        self.q.published(self.q.next_publication())
        self.assertFalse(self.q.batch([a, b, c], 18))
        self.assertEqual(len(self.q.batch([message(4), message(5)], 18)), 2)

    def test_no_head_of_line_blocking(self):
        pending = message(6, "intent")
        self.q.batch([pending], 1)
        self.q.notice(notice(3))
        self.assertIsNone(self.q.next_publication())
        self.assertEqual(len(self.q.batch([pending, message(9)], 5)), 1)
        self.q.notice(notice(2))
        self.q.published(self.q.next_publication())
        self.assertEqual(self.q.next_publication()["height"], 3)
        self.assertEqual(self.q.batch([pending], 14), [("intent", pending["item"])])

    def test_bad_reference_or_chain(self):
        bad = message(0)
        bad["item"]["body"]["n"] = 10
        self.assertFalse(self.q.batch([bad, None, {}], 10))
        self.q.notice(dict(notice(2), chain="different"))
        self.assertIsNone(self.q.next_publication())

    def test_conflict_halts(self):
        self.q.notice(notice(2))
        with self.assertRaises(ValueError):
            self.q.notice(dict(notice(2), cid="other"))
        self.assertIsNone(self.q.next_publication())
        self.assertFalse(self.q.batch([message(4)], 1))


if __name__ == "__main__":
    unittest.main()
