from copy import deepcopy
from unittest import TestCase
from unittest.mock import Mock, patch

from qualification import engine_queue as queue


class TestQueueRefusals(TestCase):
    def setUp(self):
        submissions = {
            name: {"job": name, "spec": f"{name}-spec", "evidence": f"{name}-evidence"}
            for name in queue.LABELS
        }
        verdicts = {name: f"{name}-verdict" for name in queue.LABELS}
        self.registered = queue.refusal_cases(submissions, verdicts)
        self.controls = [
            {"case": case, "height": height, "reason": reason, "packet": {"body": self.body(actor, action, data)}}
            for case, (height, actor, action, data, reason) in self.registered.items()
        ]
        self.history = Mock()
        self.history.read_seal.return_value = {"native_block": {"body": {}}}

    @staticmethod
    def body(actor, action, data):
        return {"kind": "compute", "actor": actor, "payload": {"action": action, "input": deepcopy(data)}}

    def test_only_the_complete_registered_set_can_start_replay(self):
        self.history.read_seal.side_effect = AssertionError("incomplete evidence reached replay")
        for controls in ([], self.controls[:-1], self.controls[:-1] + [self.controls[0]]):
            with self.assertRaisesRegex(ValueError, "registered queue refusal|repeated queue refusal"):
                queue.verify_refusals(self.history, controls, self.registered)

    def test_replay_uses_registered_checkpoint_and_signed_intent(self):
        chain = Mock()
        self.history.advance.return_value = (chain, 0)
        chain.transaction.side_effect = (
            lambda kind, actor, payload, valid_for: self.body(actor, payload["action"], payload["input"])
        )
        with (
            patch.object(queue.ledger, "block_id", return_value="certified-tip"),
            patch.object(queue.native_sdk, "proposal", side_effect=lambda _, actor, action, data: self.body(actor, action, data)),
            patch.object(queue, "prove_refusal") as replay,
        ):
            self.assertEqual(queue.verify_refusals(self.history, self.controls[::-1], self.registered), list(self.registered))
            self.assertEqual(replay.call_count, 5)
            self.assertEqual([call.args[0] for call in self.history.advance.call_args_list], [6, 6, 9, 9, 12])
            for field, value in (("height", 9), ("reason", "")):
                changed = deepcopy(self.controls)
                changed[0][field] = value
                with self.assertRaisesRegex(ValueError, "queue refusal checkpoint or reason differs"):
                    queue.verify_refusals(self.history, changed, self.registered)
            changed = deepcopy(self.controls)
            changed[0]["packet"]["body"]["actor"] = queue.SPONSOR
            with self.assertRaisesRegex(ValueError, "queue refusal intent differs"):
                queue.verify_refusals(self.history, changed, self.registered)
            self.assertEqual(replay.call_count, 5)
