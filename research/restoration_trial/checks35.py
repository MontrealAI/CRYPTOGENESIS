"""Public regression controls. No private material and no live actions."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from bind35 import qualify, PIN
from learn35 import compare, cycle
from cryptogenesis.research_storage import retained
from ordering34 import workload, admission


class Review(unittest.TestCase):
    def test_pin(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"fake"
            path.write_bytes(b"unrelated")
            for digest in (PIN, "0"*64):
                with self.assertRaises(ValueError):
                    qualify(path, digest)

    def test_new_evidence(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            pin = cycle(root)
            self.assertEqual(cycle(root, pin), pin)
            self.assertEqual(retained(root, pin)["authority"], "none")
            (root/(pin+".json")).write_bytes(b"{}")
            with self.assertRaises(ValueError):
                cycle(root, pin)

    def test_comparisons(self):
        ref = dict.fromkeys("work rights threat quality resources origin baseline".split(), "fixed")
        ref.update(dict.fromkeys("wall_ns cpu_ns peak_bytes storage wire energy_mj cost_micros".split(), 10))
        ref.update(dict.fromkeys("independent finality ownership obligations supply recovery".split(), True))
        for k, v in ref.items():
            with self.assertRaises(ValueError):
                compare(ref, dict(ref, **{k: False if type(v) is bool else None}))
        with self.assertRaises(ValueError):
            compare(ref, dict(ref, work="smaller"))
        self.assertEqual(compare(ref, dict(ref, wire=20)), "retain incumbent")
        self.assertEqual(compare(ref, dict(ref, wire=20, storage=1)), "tradeoff unresolved")
        self.assertEqual(compare(ref, dict(ref, wire=1)), "refer for independent predecessor review")

    def test_observation(self):
        for seed in (17, 43, 99):
            for demand in (16, 32, 48):
                rows = workload(seed, demand, 0)
                for loss in (1, 2):
                    for a, b in zip(rows, workload(seed, demand, loss), strict=True):
                        self.assertEqual(a._replace(seen=b.seen), b)
                        self.assertEqual(admission(b) == float("inf"), loss == 2 and a.targeted)


if __name__ == "__main__":
    unittest.main()
