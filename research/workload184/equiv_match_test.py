"""Pure accounting controls on synthetic fixtures. No replay or benchmark credit."""
from copy import deepcopy
import unittest

from research.workload184 import equiv_match, plan


class Pairing(unittest.TestCase):
    def test_role_deltas_and_counts(self):
        for seed in plan.SEEDS:
            delta, actions, counts = equiv_match.expected(seed)
            fees = actions.copy()
            fees.update(actions)
            native = {"seed": seed, "height": 41, "escrow": 0, "balances": {"collector": 100082},
                      "latency": {k: {"n": n} for k, n in counts.items()}}
            opening = dict.fromkeys(plan.ROLES, 10**21)
            eth = {"seed": seed, "transactions": 41, "escrow": 0, "balances": {}, "fee_wei": fees.total(),
                   "latency": deepcopy(native["latency"])}
            for role in plan.ROLES:
                eth["balances"][role] = opening[role] + delta[role] - fees[role]
                native["balances"][role] = 100000 + delta[role] - 2*actions[role]
            result = equiv_match.paired(seed, eth, opening, fees, actions, native)
            self.assertEqual((result["payments"], result["completed_jobs"], result["refunded"]), (32, 1, 1))
            self.assertEqual((delta["sponsor"], delta["worker"]), (-20, 20))
            for changed in ({"fee_wei": 0}, {"escrow": 1}, {"transactions": 40}, {"seed": "wrong"},
                            {"balances": {**eth["balances"], "sponsor": 0}},
                            {"latency": {**eth["latency"], "paid": {"n": 5}}}):
                with self.assertRaises(ValueError):
                    equiv_match.paired(seed, {**eth, **changed}, opening, fees, actions, native)


if __name__ == "__main__":
    unittest.main()
