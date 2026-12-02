from copy import deepcopy
import unittest

from cryptogenesis import ledger, monetary_audit, omega_reserve, sdk, wallet
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute.batch_campaign import material


class AuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        crypto, seats, keys, genesis = material()
        reserve = "sponsor-1"
        genesis["native_asset"] = {"symbol": "TEST", "decimals": 2}
        genesis["omega_treasury"] = {"schema": "sov.valueless-treasury.v1", "account": "collector"}
        genesis["accounts"][reserve]["balance"] = 2**53 + 1
        total = sum(a["balance"] for a in genesis["accounts"].values())
        genesis["omega_reserve"] = {
            "profile": omega_reserve.PROFILE, "ceiling": total, "account": reserve, "threshold": 2,
            "reviewers": ["reviewer-0", "reviewer-1"],
            "affiliations": {name: name for name in genesis["accounts"] | genesis["governors"]},
        }
        chain = StandardNativeLedger(genesis, crypto)
        network = SealingFixture(chain, seats, keys)
        body = chain.transaction("transfer", "worker-0", {"to": "collector", "amount": 23})
        network.include(ledger.envelope(body, wallet.sign_message(crypto, keys["worker-0"], ledger.tx_message(body))))
        final = network.ledger
        cls.genesis, cls.seals = genesis, network.seals
        cls.crypto, cls.reserve = crypto, reserve
        cls.pins = {"chain_id": final.chain_id, "height": final.height, "block_id": final.tip,
                    "state_root": final.state_commitment()}

    def test_exact_buckets_and_authenticated_account_including_fee(self):
        report = monetary_audit.verify_history(self.genesis, iter(self.seals), pins=self.pins,
                                               accounts=["collector"], backend=self.crypto)
        self.assertEqual(int(report["ceiling_base_units"]), sum(map(int, report["allocations"].values())))
        for checkpoint in report["checkpoints"]:
            self.assertEqual(sum(map(int, checkpoint["custody"].values())), int(report["ceiling_base_units"]))
            self.assertEqual(checkpoint["custody"]["frontier_reserve"], "9007199254740993")
            self.assertEqual(checkpoint["reserve_committed"], "0")
        value = report["account_proofs"]["collector"]
        end = report["checkpoints"][-1]["custody"]
        self.assertEqual(end["treasury"], "25")
        self.assertEqual(value["base_units"], end["treasury"])
        pin = self.pins
        with self.assertRaises(ValueError):
            sdk.verify_balance_proof(value["proof"], chain_id=pin["chain_id"], height=1, tip=pin["block_id"],
                                     state_root=pin["state_root"], account="worker-0")

    def test_chain_height_certification_root_and_allocation_are_bound(self):
        tampered = deepcopy(self.seals)
        tampered[0]["native_block"]["certificate"] = {}
        redistributed = deepcopy(self.genesis)
        redistributed["accounts"]["worker-0"]["balance"] += 1
        redistributed["accounts"]["worker-1"]["balance"] -= 1
        wrong_ceiling = deepcopy(self.genesis)
        wrong_ceiling["omega_reserve"]["ceiling"] += 1
        cases = [(self.genesis, tampered, self.pins), (self.genesis, [], self.pins),
                 (self.genesis, self.seals * 2, self.pins), (redistributed, self.seals, self.pins),
                 (wrong_ceiling, self.seals, self.pins),
                 (self.genesis, self.seals, self.pins | {"height": True}),
                 (self.genesis, self.seals, self.pins | {"state_root": self.pins["chain_id"]})]
        for index, (genesis, seals, pins) in enumerate(cases):
            with self.subTest(case=index), self.assertRaises(ValueError):
                monetary_audit.verify_history(genesis, seals, pins=pins, backend=self.crypto)

    def test_negative_or_unknown_compute_balances_cannot_hide_custody(self):
        data = {"accounts": {"r": {"balance": 5}, "t": {"balance": 3}, "p": {"balance": 8}},
                "compute": {"contracts": {"1": {"balance": 99}}, "jobs": {"a": {"escrow": 5}},
                            "evm": {"1": {"balance": 13}}}}
        buckets = monetary_audit._custody(data, "r", "t")
        self.assertEqual(sum(buckets.values()), 133)
        data["compute"]["evm"]["1"]["balance"] = -1
        with self.assertRaises(ValueError):
            monetary_audit._custody(data, "r", "t")
        data["compute"]["evm"] = {}
        data["compute"]["new_vault"] = {"principal": 17}
        with self.assertRaisesRegex(ValueError, "unrecognized Compute custody"):
            monetary_audit._custody(data, "r", "t")
