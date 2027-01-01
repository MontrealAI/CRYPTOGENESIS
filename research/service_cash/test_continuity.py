"""Native rule and record proof tests. No certificates, signatures or chain creation."""
from hashlib import sha256
from itertools import product
from types import SimpleNamespace
from unittest import TestCase

from cryptogenesis import codec, state_pages
from sovereign_compute import native_jobs, omega_capital
from .alpha_history import verify as verify_alpha
from .readiness import admission, compare, schedule
from .receipt import inspect_job, read_checkpoint


class Funding(TestCase):
    def test_floor_is_exact_for_remaining_readiness(self):
        for n in range(1, 8):
            for unit in (1, 2):
                future = max(sum(path) * 10 for path in product((1, 2), repeat=n-1))
                for held in (0, 7):
                    need = held + future + unit * 11
                    for cash in (need - unit - 1, need - 1, need, need + 1):
                        result = admission(cash, held=held, remaining=n, unit=unit)
                        self.assertEqual(result["with_order_gap"], max(0, need - cash))
                        self.assertEqual(result["readiness_gap"], max(0, need - unit - cash))

    def test_zero_demand_and_adverse_dispatch(self):
        path = [{"m": {"income": 300, "t": i, "value": 0, "power": 50},
                 "slates": [{"total": 207, "cost": 100, "key": 123}]} for i in range(12)]
        self.assertEqual(schedule(path, "choice", 240)["actual_cost"], 240)
        with self.assertRaises(ValueError):
            schedule(path, "choice", 239)
        for item in path:
            item["m"]["value"] = 400
        for budget in range(240, 265):
            with self.subTest(budget=budget):
                result = schedule(path, "choice", budget)
                self.assertEqual(result["orders"], (budget-240)//2)
                self.assertEqual(result["declined_for_security"] + result["orders"], 12)

    def test_known_opening_cost_is_not_a_forecast(self):
        path = [{"m": {"income": 300, "t": i, "value": 400, "power": 50 if i else 100},
                 "slates": [{"total": 207, "cost": 100, "key": 123}]} for i in range(12)]
        self.assertEqual(schedule(path, "choice", 230)["orders"], 0)
        self.assertEqual(schedule(path, "choice", 231)["orders"], 1)
        self.assertEqual(schedule(path, "choice", 253)["orders"], 12)
        path[0]["m"]["power"] = 50
        with self.assertRaises(ValueError):
            schedule(path, "choice", 231)

    def test_noncanonical_or_unavailable_money(self):
        for held in (True, -1, 3.0, 242):
            with self.assertRaises(ValueError):
                admission(240, held=held, remaining=12, unit=2)
        with self.assertRaises(ValueError):
            compare(b"changed stream")


class Job(TestCase):
    def setUp(self):
        # Exercise the actual native escrow and page-proof functions on unit state only.
        state = {"accounts": {role: {"balance": 2 if role == "reviewer" else 100}
                              for role in ("client", "worker", "reviewer", "arbiter")},
                 "compute": {"jobs": {}, "contracts": {}, "grants": {}, "receipts": {}}}
        self.chain = SimpleNamespace(_state=state, state=state, height=0, tip="unit", chain_id="unit",
                                     genesis={"native_asset": {"symbol": "TEST"}},
                                     compute_config=lambda: {"base_fee": 3, "fuel_price": 1, "profile": "test"},
                                     state_commitment=lambda: state_pages.root(state_pages.index(state)))
        self.spec = codec.digest("unit-terms", 1)
        self.evidence = codec.digest("unit-evidence", 2)
        self.action("client", "commission", spec=self.spec, worker="worker", reviewer="reviewer",
                    arbiter="arbiter", expires=12, amount=53)

    def action(self, who, what, **data):
        def credit(account, units):
            self.chain.state["accounts"][account]["balance"] += units
        native_jobs.apply(self.chain.state, who, "job_" + what, {"job": "order", **data},
                          self.chain.height + 1, credit)
        self.chain.height += 1

    def check(self, sponsor="client", spec=None, **overrides):
        pin = dict(chain_id="unit", tip="unit", height=self.chain.height, state_root=self.chain.state_commitment())
        return inspect_job(self.chain, pin | overrides, "order", sponsor, spec or self.spec)

    def test_dispute_settle_and_no_retry(self):
        self.action("worker", "submit", spec=self.spec, evidence=self.evidence)
        row = self.check()
        review, = [a for a in row["phase_options_at_next_height"] if a["action"] == "review"]
        self.assertEqual(review["minimum_self_funding_gap_atoms"], "1")
        self.assertEqual((row["escrow_atoms"], row["paid_atoms"]), ("53", "0"))
        self.action("worker", "dispute", challenge=codec.digest("unit-challenge", 3))
        options = self.check()["phase_options_at_next_height"]
        self.assertEqual([(o["role"], o["action"]) for o in options], [("arbiter", "review")])
        approved = dict(spec=self.spec, evidence=self.evidence, verdict=codec.digest("unit-verdict", 4))
        self.action("arbiter", "review", approve=True, **approved)
        self.action("client", "accept", **approved)
        self.assertEqual(self.check()["paid_atoms"], "0")
        self.action("worker", "settle")
        final = self.check()
        self.assertEqual((final["status"], final["paid_atoms"], final["escrow_atoms"]), ("settled", "53", "0"))
        self.assertFalse(final["phase_options_at_next_height"] or final["retry"])
        with self.assertRaises(ValueError):
            self.action("worker", "settle")

    def test_expiry_refund_and_no_retry(self):
        self.chain.height = 11
        self.assertNotIn("refund", [o["action"] for o in self.check()["phase_options_at_next_height"]])
        self.chain.height = 12
        self.action("client", "refund")
        row = self.check()
        self.assertEqual((row["paid_atoms"], row["refunded_atoms"], row["escrow_atoms"]), ("0", "53", "0"))
        self.assertFalse(row["phase_options_at_next_height"] or row["retry"])

    def test_alpha_rejects_untrusted_archive_before_opening(self):
        with self.assertRaisesRegex(ValueError, "expected exact ALPHA"):
            verify_alpha(b"not the authenticated archive")

    def test_alpha_head_and_ambiguous_pin(self):
        original = dict(chain_id="chain", height=22, block_id="block", state_root="root")
        raw = codec.canonical(original)
        self.assertEqual(read_checkpoint(raw, sha256(raw).hexdigest())["tip"], "block")
        raw = codec.canonical(original | {"tip": "other"})
        with self.assertRaises(ValueError):
            read_checkpoint(raw, sha256(raw).hexdigest())

    def test_nonstandard_routes_refused(self):
        for field in ("milestone", "meter", "capital"):
            row = self.chain.state["compute"]["jobs"]["order"]
            row[field] = {}
            with self.assertRaises(ValueError):
                self.check()
            del row[field]
        self.chain.genesis["contribution_pool"] = {"account": "client"}
        with self.assertRaisesRegex(ValueError, "institutional"):
            self.check()

    def test_reinvestment_carries_the_original_sale_and_deductions(self):
        self.chain.state["accounts"]["buyer"] = {"balance": 10}
        self.chain.genesis.update({omega_capital.FIELD: omega_capital.PROFILE,
                                   "frontier_institution": "present", "contribution_pool": {"account": "pool"}})
        jobs = self.chain.state["compute"]["jobs"]
        identity = omega_capital.job_id("3" * 64)
        row = jobs[identity] = jobs.pop("order")
        basis = row["capital"] = dict(purchase="3" * 64, buyer="buyer", gross=65, contract=1,
                                      fees={"4" * 64: 1}, sale_fee_units=2, reinvestment_fee_units=3,
                                      expenses_units=0, cost_evidence=None, refund_units=2, refund_reserve_units=1)

        def inspect():
            pin = dict(chain_id="unit", tip="unit", height=self.chain.height, state_root=self.chain.state_commitment())
            return inspect_job(self.chain, pin, identity, "client", self.spec)

        receipt = inspect()
        self.assertEqual([receipt[k] for k in ("sale_atoms", "reinvested_atoms", "seller_fee_atoms",
                                               "buyer_refund_atoms", "refund_reserve_atoms", "unallocated_atoms")],
                         ["65", "53", "6", "2", "1", "3"])
        basis["gross"] = 61
        with self.assertRaises(ValueError):
            inspect()
        basis.update(gross=65, purchase="9" * 64)
        with self.assertRaises(ValueError):
            inspect()

    def test_different_order_or_authority_fails(self):
        for bad in (dict(tip="other"), dict(height=2), dict(chain_id="other"), dict(state_root="other"),
                    dict(sponsor="reviewer"), dict(spec=codec.digest("unit-terms", 2))):
            with self.assertRaises(ValueError):
                self.check(**bad)
        self.chain.genesis["financial_authority"] = "unexpected"
        with self.assertRaises(ValueError):
            self.check()
        with self.assertRaises(ValueError):
            read_checkpoint(b"{} ", sha256(b"{}").hexdigest())
