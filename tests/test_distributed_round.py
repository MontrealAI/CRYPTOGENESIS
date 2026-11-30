from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from cryptogenesis.ledger import LedgerError
from cryptogenesis.wallet import read_json
from qualification.distributed_round import run_scenario, verify_bundle


class DistributedRoundTests(unittest.TestCase):
    def test_distributed_split_preserves_lock_and_replays_native_state(self):
        with TemporaryDirectory() as directory:
            output = Path(directory)
            report = run_scenario(4, "split-lock", output)
            self.assertEqual(report["finality_round"], 2)
            self.assertEqual(report["committed_processes"], 3)
            self.assertEqual(report["matched_fixed_lock_support"], [2, 2])
            self.assertTrue(report["restored_exact_lock_after_sigkill"])
            self.assertTrue(report["rolled_back_interrupted_write_and_retained_retry"])
            evidence = read_json(output / "rounds.json")
            self.assertEqual(verify_bundle(evidence)["balances"], {"alice": 977, "bob": 23})

            incomplete = deepcopy(evidence)
            incomplete["timeout_proofs"][0].pop()
            with self.assertRaisesRegex(LedgerError, "lacks a timeout quorum"):
                verify_bundle(incomplete)

            missing_family = deepcopy(evidence)
            signatures = next(iter(missing_family["round_finality"]["signatures"].values()))
            del signatures["ml-dsa-65"]
            with self.assertRaises(LedgerError):
                verify_bundle(missing_family)
