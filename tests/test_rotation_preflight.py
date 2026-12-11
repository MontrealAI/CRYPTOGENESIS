"""Exercise refusal paths independently from the disposable operator campaign."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase

from cryptogenesis import ledger, validator_status, wallet
from qualification.committee_rotation_campaign import RotationPlan


class RotationTests(TestCase):
    def test_checkpoint_eligibility_is_distinct_from_duty(self):
        state = {"validators": {"first": {}}, validator_status.REGISTRY: {
            "parked": {"exited": False}, "departed": {"exited": True}}}
        for role, status, eligible in (("first", "assigned", True), ("parked", "standby", True),
                                       ("departed", "retired", False), ("other", "absent", False)):
            output = validator_status.checkpoint_role(state, role)
            self.assertEqual(output[:2], (status, eligible))
            self.assertTrue(output[2] and output[3])

    def test_refuse_parent_change_or_extra_height(self):
        with TemporaryDirectory() as directory:
            plan = RotationPlan(Path(directory) / "forecast", SimpleNamespace(tip="anchor"))
            for height, tip in [(0, "other"), (1, "anchor")]:
                with self.assertRaises(ledger.LedgerError):
                    plan.check(SimpleNamespace(height=height, tip=tip))

    def test_refuse_changed_proposal(self):
        with TemporaryDirectory() as directory:
            parent = SimpleNamespace(height=0, tip="anchor", prepare_block=lambda txs: {"transactions": txs})
            plan = RotationPlan(Path(directory) / "forecast", parent)
            plan.tips.append(ledger.block_id({"transactions": [{"amount": 17}]}))
            wallet.write_json(plan.directory / "1", {"amount": 17})
            self.assertEqual(plan.intent(parent), {"amount": 17})
            wallet.write_json(plan.directory / "1", {"amount": 18}, replace=True)
            with self.assertRaises(ledger.LedgerError):
                plan.intent(parent)
