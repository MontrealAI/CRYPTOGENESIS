import json
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from sovereign import check_team, extract_checked, tally, unique, WHEEL


class Duties(unittest.TestCase):
    def test_no_double_count_or_outbox_omission(self):
        votes = tally(set("abcd"), set("abc"), set("ad"), set(), [])
        self.assertEqual(sum(v["performed"] for v in votes.values()), 4)
        self.assertEqual(votes["d"], dict(assigned=1, performed=1, included=0, missed=0, unknown=0))

    def test_missing_not_credited(self):
        votes = tally(set("abcde"), set("abc"), set(), {"d"}, ["d", "e"])
        self.assertEqual(votes["d"]["unknown"], 1)
        self.assertEqual(votes["e"]["missed"], 1)
        self.assertEqual(votes["e"]["performed"], 0)

    def test_unassigned_and_missing_mismatch(self):
        for outbox, unobserved in [({"e"}, ["d"]), (set(), [])]:
            with self.assertRaises(ValueError):
                tally(set("abcd"), set("abc"), outbox, set(), unobserved)

    def test_common_position_and_stable_workers(self):
        workers = {r: dict(height=9, tip="t", active=i < 4, pid=i + 20) for i, r in enumerate("abcde")}
        args = (set("abcde"), set("abcd"), 9, "t")
        pids = check_team(workers, *args, None)
        for name, value in [("height", 8), ("tip", "u"), ("active", True), ("pid", 20), ("pid", 99)]:
            changed = deepcopy(workers)
            changed["e"][name] = value
            with self.assertRaises(ValueError):
                check_team(changed, *args, pids)
        del workers["a"]
        with self.assertRaises(ValueError):
            check_team(workers, *args, pids)

    def test_duplicate_identity(self):
        with self.assertRaises(ValueError):
            json.loads('{"seat-1":{}, "seat-1":{}}', object_pairs_hook=unique)

    def test_unpinned_wheel(self):
        with TemporaryDirectory() as t:
            p = Path(t) / "wheel"
            p.write_bytes(b"substitution")
            with self.assertRaisesRegex(ValueError, "wrong pinned file"):
                extract_checked(p, WHEEL, Path(t) / "lib")


if __name__ == "__main__":
    unittest.main()
