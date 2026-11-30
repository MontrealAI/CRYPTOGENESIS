from pathlib import Path
import tempfile
import unittest

from cryptogenesis import codec, dashboard, ledger, research, testnet


class InterruptedNetwork:
    """Apply real signed ledger transitions with deterministic transport interruptions."""

    def __init__(self, path):
        self.path = path
        self.state = ledger.genesis_state(testnet.initialize(path))
        self.height = 0
        self.receipts = {}
        self.requests = []
        self.interrupt = None

    def status(self):
        return {"state": self.state, "height": self.height}

    def submit(self, tx):
        self.requests.append(tx)
        interruption, self.interrupt = self.interrupt, None
        if interruption == "before":
            raise TimeoutError("transport interrupted before finalization")
        tx_id = codec.digest(tx)
        if tx_id in self.receipts:
            return self.receipts[tx_id]
        self.state = ledger.transition(self.state, tx)
        self.height += 1
        self.receipts[tx_id] = self.status()
        if interruption == "after":
            raise TimeoutError("finalization response was interrupted")
        return self.receipts[tx_id]

    def keys(self, name):
        return testnet.read(self.path / "keys" / f"{name}.json")


class DashboardTests(unittest.TestCase):
    def test_exact_envelopes_survive_restart_and_uncertain_finality(self):
        with tempfile.TemporaryDirectory() as directory:
            network = InterruptedNetwork(Path(directory) / "net")
            evidence = Path(directory) / "survival.json"
            operator = dashboard.Operator(network, evidence)

            network.interrupt = "after"
            with self.assertRaises(TimeoutError):
                operator.action({"action": "wallet"})
            wallet_tx = operator.saved_wallet()["pending"]["transaction"]
            operator = dashboard.Operator(network, evidence)
            created = operator.action({"action": "retry-pending"})
            self.assertEqual(network.requests[-2:], [wallet_tx, wallet_tx])
            self.assertEqual(network.height, 1)
            self.assertIsNone(operator.saved_wallet()["pending"])

            network.interrupt = "after"
            with self.assertRaises(TimeoutError):
                operator.action({"action": "faucet"})
            faucet_tx = operator.saved_wallet()["pending"]["transaction"]
            self.assertEqual(operator.action({"action": "faucet"})["wallet"]["balance"], 100)
            self.assertEqual(network.requests[-2:], [faucet_tx, faucet_tx])
            self.assertEqual(network.height, 2)
            self.assertEqual(operator.action({"action": "faucet"})["wallet"]["balance"], 100)
            self.assertEqual(network.height, 2)

            with self.assertRaises(ledger.LedgerError):
                operator.action({"action": "transfer", "to": "unknown", "amount": 10})
            self.assertIsNone(operator.saved_wallet()["pending"])

            network.interrupt = "after"
            transfer = {"action": "transfer", "to": "bob", "amount": 10}
            with self.assertRaises(TimeoutError):
                operator.action(transfer)
            transfer_tx = operator.saved_wallet()["pending"]["transaction"]
            with self.assertRaises(dashboard.PendingOperation):
                operator.action({**transfer, "amount": 11})
            self.assertEqual(operator.action(transfer)["wallet"]["balance"], 90)
            self.assertEqual(network.requests[-2:], [transfer_tx, transfer_tx])
            self.assertEqual(network.height, 3)

            network.interrupt = "before"
            with self.assertRaises(TimeoutError):
                operator.action({"action": "prepare-recovery"})
            retained = operator.saved_wallet()
            recovery_tx = retained["pending"]["transaction"]
            operator = dashboard.Operator(network, evidence)
            recovered = operator.action({"action": "prepare-recovery"})
            self.assertEqual(operator.saved_wallet()["key_sets"], retained["key_sets"])
            self.assertEqual(network.requests[-2:], [recovery_tx, recovery_tx])
            self.assertTrue(recovered["wallet"]["recovery_ready"])
            self.assertEqual(recovered["wallet"]["id"], created["wallet"]["id"])
            self.assertEqual(network.height, 4)

            network.interrupt = "after"
            with self.assertRaises(TimeoutError):
                operator.action({"action": "recover"})
            recovery_tx = operator.saved_wallet()["pending"]["transaction"]
            recovered = operator.action({"action": "retry-pending"})
            self.assertEqual(network.requests[-2:], [recovery_tx, recovery_tx])
            self.assertFalse(recovered["wallet"]["recovery_ready"])
            self.assertEqual(recovered["wallet"]["id"], created["wallet"]["id"])
            self.assertEqual(recovered["wallet"]["balance"], 90)
            self.assertEqual(network.height, 5)

    def test_research_summary_exposes_proposal_after_checkpoint_resume(self):
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory) / "research.json"
            research.run_cycle(state, steps=2)
            partial = dashboard.research_summary(state)
            self.assertEqual(partial["stage"], "invent")
            self.assertIsNone(partial["proposal"])
            self.assertIsNone(partial["verification"])
            research.run_cycle(state)
            completed = dashboard.research_summary(state)
            self.assertTrue(completed["complete"])
            self.assertEqual(len(completed["proposal"]["sources"]), 8)
            self.assertTrue(all(check["passed"] for check in completed["verification"]["checks"]))
            self.assertTrue(all(check["name_fr"] for check in completed["verification"]["checks"]))


if __name__ == "__main__":
    unittest.main()
