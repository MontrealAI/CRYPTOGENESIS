"""Independent finite cross-checks of arithmetic, source pins and modeled assumptions."""
import itertools
import json
import shutil
import tempfile
import unittest
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

if __package__:
    from . import costs, study as s
else:
    import costs
    import study as s


class Study(unittest.TestCase):
    def test_rosters_by_enumeration(self):
        for size in range(1, 9):
            for committee in range(1, size+1):
                for bad in range(size+1):
                    rows = itertools.combinations(range(size), committee)
                    counts = Counter(sum(i < bad for i in row) for row in rows)
                    self.assertEqual(s.draw(size, bad, committee),
                                     [counts[i] for i in range(committee+1)])

    def test_tickets_by_enumeration(self):
        for bad in range(6):
            rows = itertools.product(range(5), repeat=4)
            counts = Counter(sum(i < bad for i in row) for row in rows)
            self.assertEqual(s.draw(5, bad, 4, replace=True), [counts[i] for i in range(5)])

    def test_unreachable_quorum_by_enumeration(self):
        for size in range(1, 10):
            q = (2*size)//3+1
            choices = list(map(set, itertools.combinations(range(size), q)))
            self.assertEqual(min(len(x & y) for x in choices for y in choices), 2*q-size)
            self.assertTrue(any(not (x & set(range(size-q))) for x in choices))
            self.assertFalse(any(not (x & set(range(size-q+1))) for x in choices))

    def test_corruption_and_uptime_jointly(self):
        for bad in range(7):
            observed = total = 0
            for sample in itertools.combinations(range(6), 4):
                for outage in itertools.product(range(3), repeat=4):
                    total += 1
                    observed += sum(i >= bad and live != 0 for i, live in zip(sample, outage)) < 3
            self.assertEqual(s.outage(s.draw(6, bad, 4), 3, F(1, 3)), F(observed, total))

    def test_boundaries(self):
        for args in [(5, 0, 6), (5, 6, 4), (4, True, 3), (4, 0, 0)]:
            with self.assertRaises(ValueError):
                s.draw(*args)
        self.assertEqual(s.outage(s.draw(100, 0, 19), 13, F(1)), 1)
        self.assertEqual(s.outage(s.draw(100, 0, 19), 13, F(0)), 0)
        self.assertEqual(s.tail([1, 2], -1), 1)
        self.assertEqual(s.tail([1, 2], 2), 0)
        self.assertEqual(s.committee(115, 10)["q"], 77)

    def test_coverage_is_separate(self):
        def renewal(*, workers=(6, 6, 6, 6), held=0):
            return s.renewal(207, 3, 231, 12, workers, [held, 0, 0, 0, 0, 0])
        self.assertTrue(renewal()["coverage_only"])
        self.assertFalse(renewal(held=1)["coverage_only"])
        self.assertFalse(renewal(workers=(10**9, 6, 6, 5))["coverage_only"])
        self.assertEqual(renewal()["authority"], "none")
        self.assertEqual(renewal()["liquidity"], 207 + 20*3)
        with self.assertRaises(ValueError):
            renewal(held=-1)

    def test_incentive_strictness(self):
        for b, d, h in itertools.product((0, 10), (2, 50, 90), (0, 20)):
            fee = s.cover(30, b, F(d, 100), F(2, 100), F(h, 100))
            if d == 2:
                self.assertIsNone(fee)
                continue
            def prefers(v):
                return 98*(100-h)*v - 30*10_000 > (100-d)*(100-h)*v + b*10_000
            self.assertTrue(prefers(fee))
            self.assertFalse(prefers(fee-1))

    def test_source_members(self):
        inputs = s.observations()
        self.assertEqual(inputs["full_peer_rounds"]["bytes_total"], 15_083_607)
        self.assertEqual(inputs["separate_direct_certificates"]["bytes_saved_each_complete_copy"], 20_991_073)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(s.ROOT / "inputs", root / "inputs")
            for filename in s.PINS:
                path = root / "inputs" / filename
                original = path.read_bytes()
                path.write_bytes(original + b" ")
                with self.assertRaises(ValueError):
                    s.observations(root)
                path.write_bytes(original)

    def test_benchmark_pins(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            names = ["lookup.json", "protocol.md", "lookup.mjs"]
            for name in names:
                shutil.copyfile(s.ROOT / name, root / name)
            self.assertEqual(s.lookup(root), s.lookup())
            for name in names:
                path = root / name
                original = path.read_bytes()
                path.write_bytes(original + b" ")
                with self.assertRaises(ValueError):
                    s.lookup(root)
                path.write_bytes(original)

    def test_no_invented_costs(self):
        values = dict.fromkeys(costs.LINES, 1)
        self.assertIsNone(costs.quote(values, 0)["per_useful_exact"])
        self.assertEqual(F(costs.quote(values, 3)["per_useful_exact"]), F(len(values), 3))
        values["power"] = None
        self.assertIsNone(costs.quote(values, 3)["per_useful_exact"])
        with self.assertRaises(ValueError):
            costs.quote({"compute": 0}, 3)
        with self.assertRaises(ValueError):
            costs.unique([("power", 1), ("power", 1)])

    def test_block_sensitivity(self):
        for row in costs.loads():
            for name, size in [("one_each", 1), ("nine_each", 9), ("sixty_four_each", 64)]:
                self.assertLess((row[name]-1)*size, row["instructions"])
                self.assertGreaterEqual(row[name]*size, row["instructions"])

    def test_complete_reproduction(self):
        self.assertEqual(s.main(), json.loads((s.ROOT / "results.json").read_bytes()))


if __name__ == "__main__":
    unittest.main()
