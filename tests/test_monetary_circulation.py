import unittest
from unittest.mock import patch

from cryptogenesis import monetary_audit
from qualification.institution_fixture import material
from qualification.unified_rules import StandardNativeLedger


class MonetaryCirculationTests(unittest.TestCase):
    def test_native_enrollment_genesis_replays_and_partitions(self):
        crypto, _, _, genesis = material()
        chain = StandardNativeLedger(genesis, crypto)
        pins = {"chain_id": chain.chain_id, "height": 0, "block_id": chain.tip, "state_root": chain.state_commitment()}
        audit = monetary_audit.verify_history(genesis, [], pins=pins, backend=crypto)
        row = audit["checkpoints"][0]
        counts = row["circulation"]["excluded_units_by_category"]
        balance = lambda name: genesis["accounts"][name]["balance"]
        self.assertEqual(int(counts["unvested_principal"]), balance("test-vesting"))
        self.assertEqual(int(counts["governed_budgets"]), balance("field-budget"))
        self.assertEqual(int(row["circulation"]["account_circulation_units"]) + sum(map(int, counts.values())),
                         int(row["supply"]))

    def test_pool_split_escrow_and_partially_vested_account(self):
        genesis = {"monetary_constitution": {"budgets": {"program": "budget"}},
                   "contribution_pool": {"account": "fund"}}
        state = {"accounts": {n: {"balance": v} for n, v in (("budget", 13), ("fund", 7), ("worker", 21))}}
        buckets = {"frontier_reserve": 11, "treasury": 3, "evm_contracts": 5, "wasm_contracts": 9,
                   "job_escrow": 2, "original_job_escrow": 8, "liquid_non_designated_accounts": 41}
        with patch("cryptogenesis.monetary_constitution.inspection",
                   return_value={"vesting": {"worker": {"locked": 6}}}):
            result = monetary_audit._circulation(genesis, state, 3, buckets)
        self.assertEqual(result["account_circulation_units"], "15")
        self.assertEqual(result["excluded_units_by_category"]["all_job_escrow"], "10")
        self.assertEqual(result["excluded_units_by_category"]["contribution_pool_cash"], "7")
        self.assertEqual(sum(map(int, result["excluded_units_by_category"].values())) + 15, sum(buckets.values()))

    def test_legacy_layout_and_large_exact_integer(self):
        units = 2**54 + 1
        buckets = {"frontier_reserve": 8, "treasury": 3, "evm_contracts": 2, "wasm_contracts": 1,
                   "job_escrow": 7, "liquid_non_designated_accounts": units}
        result = monetary_audit._circulation({}, {"accounts": {}}, 0, buckets)
        self.assertEqual(result["account_circulation_units"], str(units))
        self.assertEqual(result["excluded_units_by_category"]["all_job_escrow"], "7")
