from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from cryptogenesis.ledger import LedgerError
from cryptogenesis.wallet import read_json, write_json
from qualification.chained_round import ENTRANT, ROTATING, exercise, verify_case


class ChainedRoundTests(unittest.TestCase):
    def test_replacement_rotation_and_restart_replay_across_heights(self):
        with TemporaryDirectory() as temporary:
            output = Path(temporary) / "four"
            report = exercise(4, output)
            self.assertEqual([event["pre_epoch"] for event in report["events"]], [0, 0, 1, 2])
            self.assertEqual(report["events"][-1]["validator_policy_versions"][ROTATING], 2)
            self.assertIn(ENTRANT, report["events"][-1]["native_signers"])
            self.assertEqual(report["retired"]["height"], 2)
            self.assertEqual(report["restart"]["after"]["initial_height"], 3)
            self.assertEqual(len(report["rotation_subquorum_signers"]), 2)
            self.assertEqual(len(report["current_precommit_rejected_by_replaced_public_keys"]), 2)
            result = verify_case(output, expected_chain_id=report["chain_id"], expected_tip=report["tip"])
            self.assertEqual(result["balances"], {"alice": 83, "bob": 17})

            earlier = read_json(output / "height-3.json")
            terminal = read_json(output / "height-4.json")
            terminal["anchor"] = earlier["anchor"]
            write_json(output / "height-4.json", terminal, replace=True)
            with self.assertRaisesRegex(LedgerError, "certified parent and roster"):
                verify_case(output)
