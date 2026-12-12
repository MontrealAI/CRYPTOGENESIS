"""Targeted controls for the separate W1 receipt readers."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from cryptogenesis import ledger, wallet
from cryptogenesis.codec import canonical
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute import native
from research.workload184 import plan, repro


def rows_for(offers):
    rows, height = [], 1
    for row in offers:
        count = len(plan.native_actions(row))
        rows.append(dict(row, heights=list(range(height, height + count)), sent_ns=row["due_ns"],
                         final_ns=row["due_ns"] + 1))
        height += count
    return rows


class OfferChecks(unittest.TestCase):
    def setUp(self):
        self.plan = plan.schedule(plan.SEEDS[0])
        self.rows = rows_for(self.plan)

    def test_declaration_and_heights(self):
        for seed in plan.SEEDS:
            declared = plan.schedule(seed)
            steps, timing = repro.bind_rows(rows_for(declared), declared)
            self.assertEqual(len(steps), 41)
            self.assertEqual({k: t["n"] for k, t in timing.items()},
                             dict(warmup=2, local=12, hot=12, burst=8, paid=1, refund=1))

    def test_omitted_or_double_counted_step_and_altered_input(self):
        for index, changes in ((-1, {"heights": [41]}), (-2, {"heights": [35, 36, 37, 38, 40]}),
                               (0, {"amount": 999}), (1, {"heights": [True]}), (1, {"sent_ns": 0})):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                rows = deepcopy(self.rows)
                rows[index].update(changes)
                repro.bind_rows(rows, self.plan)

    def test_incorrect_work_and_verdict(self):
        for field in ("spec", "evidence", "verdict"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                list(repro.actions(dict(self.plan[-2], **{field: self.plan[-1][field]})))

    def test_late_boundary_and_nearest_rank(self):
        t = repro.DEADLINE_NS
        cases = [{"due_ns": 0, "final_ns": v} for v in [*range(1, 19), t, t+1]]
        self.assertEqual(repro.stats(cases, 18), dict(n=20, p95_ns=t, p99_ns=t+1, late=1,
                                                    within_deadline=19, within_deadline_after_last_due=1))


class SignedReadback(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # One real payment, payout and refund. Test fixture times carry no performance claim.
        offers = plan.schedule(plan.SEEDS[0])
        cls.offers = [offers[3], *offers[-2:]]
        validators = tuple(f"validator-{i}" for i in range(4))
        governors = tuple(f"governor-{i}" for i in range(4))
        backend = StandardCrypto()
        keys = {k: wallet.new_keys(backend, ledger.PQ_ONLY_ALGORITHMS)
                for k in (*validators, *governors, *repro.ACCOUNTS)}
        policies = {k: ledger.make_policy(v.values()) for k, v in keys.items()}
        genesis = ledger.make_genesis(
            {k: {"balance": 100000, "policy": policies[k]} for k in repro.ACCOUNTS},
            {k: policies[k] for k in validators}, governors={k: policies[k] for k in governors},
            pq_only=True, validator_replacement=True, native_rounds=True, sustained_rounds=True,
            native_asset={"symbol": "TEST", "decimals": 0},
            native_fees={"collector": "collector", "transfer": 2, "registration": 5},
            native_compute={"profile": native.PROFILE, "base_fee": 2, "fuel_price": 1})
        fixture = SealingFixture(StandardNativeLedger(genesis, backend), validators, keys)
        for row in cls.offers:
            for actor, op, data in plan.native_actions(row):
                kind, payload = ("transfer", data) if op == "transfer" else ("compute", {"action": op, "input": data})
                body = fixture.ledger.transaction(kind, actor, payload)
                fixture.include(ledger.envelope(body, wallet.sign_message(backend, keys[actor], ledger.tx_message(body))))
        cls.genesis, cls.seals = genesis, fixture.seals
        cls.receipt = dict(seed=plan.SEEDS[0], rows=rows_for(cls.offers), tip=fixture.ledger.tip)

    def read(self, seals):
        with TemporaryDirectory() as directory, patch.object(plan, "schedule", return_value=self.offers):
            root = Path(directory)
            (root / "genesis.json").write_bytes(canonical(self.genesis))
            (root / "seals.jsonl").write_bytes(b"".join(canonical(s) + b"\n" for s in seals))
            (root / "receipt.json").write_text(json.dumps(self.receipt))
            return repro.verify(root)

    def test_all_roles(self):
        result = self.read(self.seals)
        self.assertEqual((result["height"], result["escrow"]), (8, 0))
        self.assertEqual({k: result["balances"][k] for k in ["sponsor", "worker", "reviewer", "collector"]},
                         dict(sponsor=99974, worker=100014, reviewer=99998, collector=100016))

    def test_missing_family_and_bad_signature(self):
        for family in ledger.PQ_ONLY_ALGORITHMS:
            for missing in (True, False):
                with self.subTest(family=family, missing=missing), self.assertRaises(ValueError):
                    seals = deepcopy(self.seals)
                    signatures = next(iter(seals[0]["native_block"]["certificate"].values()))
                    if missing:
                        del signatures[family]
                    else:
                        sig = signatures[family]
                        signatures[family] = ("A" if sig[0] != "A" else "B") + sig[1:]
                    self.read(seals)

    def test_short_and_extra_history(self):
        for seals in (self.seals[:-1], self.seals + self.seals[:1]):
            with self.assertRaises(ValueError):
                self.read(seals)


if __name__ == "__main__":
    unittest.main()
