from pathlib import Path
import tempfile
import unittest

from cryptogenesis.network import LocalNetwork, initialize
from cryptogenesis.operator import Operator, PendingOperation, server_for
from cryptogenesis.operator_studies import custody_study, research_view
from cryptogenesis.research import ResearchJournal


class OperatorTests(unittest.TestCase):
    def test_departing_browser_does_not_trigger_a_second_response(self):
        from unittest.mock import Mock

        with server_for(None, 0) as server:
            for failed_at in ("headers", "body"):
                with self.subTest(failed_at=failed_at):
                    handler = Mock()
                    if failed_at == "headers":
                        handler.end_headers.side_effect = ConnectionResetError()
                    else:
                        handler.wfile.write.side_effect = BrokenPipeError()
                    server.RequestHandlerClass.respond(handler, 200, b"status")
                    self.assertIs(handler.close_connection, True)
                    handler.send_response.assert_called_once_with(200)

    def test_exact_transfer_resumes_after_lost_receipt(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "network"
            initialize(root)
            with LocalNetwork(root):
                operator = Operator(root, faucet="alice")
                operator.action({"action": "wallet"})
                self.assertEqual(operator.action({"action": "faucet"})["wallet"]["balance"], "100")
                actual_resume = operator.coordinator.resume

                def interrupted(path):
                    actual_resume(path)
                    raise TimeoutError("simulated interrupted delivery of a finalized receipt")

                operator.coordinator.resume = interrupted
                intent = {"action": "transfer", "to": "bob", "amount": "17"}
                with self.assertRaises(TimeoutError):
                    operator.action(intent)
                operator = Operator(root, faucet="alice")
                self.assertEqual(operator.live()["pending_action"], {"action": "transfer"})
                with self.assertRaises(PendingOperation):
                    operator.action({**intent, "amount": "18"})
                receipt = operator.action({"action": "retry-pending"})
                self.assertEqual(receipt["height"], 3)
                self.assertEqual(receipt["wallet"]["balance"], "83")
                self.assertIsNone(operator.live()["pending_action"])
                self.assertEqual(len(operator.blocks()["blocks"]), 3)

    def test_custody_study_replay_retains_both_model_logs(self):
        with tempfile.TemporaryDirectory() as temporary:
            journal_path = Path(temporary) / "research.jsonl"
            study = custody_study(journal_path)
            self.assertEqual(custody_study(journal_path), study)
            self.assertEqual(study["cases"], 24)
            self.assertEqual(len(ResearchJournal(journal_path).inspect()), 2)
            self.assertEqual(len(list((journal_path.parent / "research-artifacts").glob("*.json"))), 2)
            view = research_view(journal_path, study)
            self.assertTrue(view["complete"])
            self.assertTrue(all(check["passed"] for check in view["verification"]["checks"]))
            self.assertIn("18 to 0", view["verification"]["checks"][0]["name"])


if __name__ == "__main__":
    unittest.main()
