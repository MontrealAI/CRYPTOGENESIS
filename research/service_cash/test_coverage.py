from unittest import TestCase
from .coverage import PAYER, REVIEW, WORKERS, funding


class Cash(TestCase):
    def setUp(self):
        self.prices = dict(zip(WORKERS, (53, 56, 51, 47)))
        self.cash = {PAYER: 231, REVIEW: 12, **dict.fromkeys(WORKERS, 6)}
        self.labels = {k: str(i) for i, k in enumerate(WORKERS)}

    def view(self, **extras):
        args = dict(value=268, owners=self.labels, zones=self.labels, reserved={})
        return funding(self.cash, self.prices, **{**args, **extras})

    def test_exact_and_one_short(self):
        row = self.view()
        self.assertEqual((row["decision"],row["committed"],row["total"]), ("COVERED_ONLY",0,267))
        for participant in self.cash:
            self.assertEqual(self.view(reserved={participant:1})["deficits"],{participant:1})

    def test_no_buyer_or_margin(self):
        for demand in (0, 266, 267):
            self.assertEqual(self.view(value=demand)["decision"], "HOLD")

    def test_common_owner_or_zone(self):
        for k in ("owners","zones"):
            self.assertEqual(self.view(**{k:dict.fromkeys(WORKERS,"one")})["decision"], "HOLD")

    def test_real_integer_required(self):
        for amount in (True, 1.0, -1):
            with self.assertRaises(ValueError):
                self.view(reserved={REVIEW:amount})

    def test_no_worker_credit_before_settlement(self):
        self.cash[WORKERS[0]] = 5
        self.assertEqual(self.view()["deficits"],{WORKERS[0]:1})
