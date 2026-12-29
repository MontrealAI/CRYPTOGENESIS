"""Opt-in deterministic controls, independent of private archives and signers."""
from collections import Counter
from hashlib import sha256
from itertools import product
import json
import sys
import unittest
from unittest.mock import patch

if __package__:
    from . import audit_series, rise_series as series
else:
    import audit_series
    import rise_series as series


class Series(unittest.TestCase):
    def test_orders_deadline_inversions_and_ties(self):
        profiles = ([1, 2, 3], [2, 1, 2], [1, 3, 3], [3, 4, 1])
        for jobs in product(profiles, repeat=4):
            exact = series.work._enumerate(jobs)[0][-1]
            self.assertEqual(series.oracle(jobs), exact)
            self.assertEqual(audit_series.optimum(jobs), exact)
            for method in ("grouped", "candidate", "ordinary"):
                table = series._solve(jobs[:2], {}, method)[1]
                row, _ = series._solve(jobs, table, method)
                self.assertEqual(row["loss"], exact)
                self.assertEqual(row["transitions"], audit_series.transitions(jobs, 2, method))
                self.assertEqual(sorted(row["order"]), [0, 1, 2, 3])
                self.assertEqual(series.work._check_loss(jobs, row["order"]), exact)

    def test_new_inputs_and_work_attribution(self):
        parents = ["s", "1", "2", "3"]
        study = series.study(parents)
        self.assertEqual([len(row["jobs"]) for row in study["orders"]], [6, 8, 10, 12])
        self.assertEqual(study["transitions"]["ordinary"], 12 * 2048)
        self.assertTrue(study["strictly_lower"])
        self.assertTrue(any(r["arms"]["candidate"]["reused"] for r in study["orders"]))
        self.assertTrue(all(x["transitions"] == 12 * 2048 for x in study["adverse"]["arms"].values()))
        self.assertFalse(study["external_value"] or study["recursive_gain"] or study["further_obligation"])
        old = series.study(parents[:-1])
        self.assertEqual(old["orders"], study["orders"][:3])
        self.assertNotEqual(series.append([], parents[0]), series.append([], parents[1]))

    def test_invalid_result_or_scope(self):
        for bad in ([], [""], ["q"] * 5):
            with self.assertRaises(ValueError):
                series.study(bad)
        with patch.object(series, "oracle", return_value=-1):
            with self.assertRaisesRegex(ValueError, "independent verifier"):
                series.study(["origin"])


def sensitivity():
    """32 unpaid, deterministic sensitivity controls over the same service profiles."""
    def outcome(a, b):
        return "lower" if a < b else "tie" if a == b else "higher"

    rows = []
    dispatch = Counter()
    outcomes = {key: Counter() for key in ("ordinary", "grouped", "cold")}
    for n in range(32):
        parents = [sha256(f"q20-unpaid/{n}/{i}".encode()).hexdigest() for i in range(4)]
        result = series.study(parents)
        work = result["transitions"]
        for name in outcomes:
            outcomes[name][outcome(work["candidate"], work[name])] += 1
        gaps = [r["dispatch"]["loss"] - r["optimum"] for r in result["orders"]]
        dispatch.update(outcome(0, x) for x in gaps)
        rows.append(dict(index=n, transitions=work, dispatch_loss_minus_optimum=gaps))
    return dict(transition_comparison=outcomes, exact_loss_vs_dispatch=dispatch,
                synthetic_only=True, TEST=0, rows=rows)


if __name__ == "__main__":
    if sys.argv[1:] == ["--sensitivity"]:
        print(json.dumps(sensitivity(), indent=2))
    else:
        unittest.main()
