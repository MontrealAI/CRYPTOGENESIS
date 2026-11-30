"""Recover a retained proposal after restarting a vote-holding process."""

from pathlib import Path
import tempfile
import unittest

from cryptogenesis.crypto import OpenSSLCrypto
from cryptogenesis.ledger import LedgerError, block_id
from cryptogenesis.network import Coordinator, LocalNetwork, VALIDATORS, initialize, request
from cryptogenesis.node import NodeError
from cryptogenesis.operations import retire, transfer
from cryptogenesis.wallet import load_wallet, read_json, save_wallet


class NetworkRecoveryTests(unittest.TestCase):
    def test_vote_survives_process_restart_during_quorum_outage(self):
        with tempfile.TemporaryDirectory(prefix="cryptogenesis-network-recovery-") as directory:
            root = Path(directory)
            initialize(root)
            first, second, third, fourth = VALIDATORS
            with LocalNetwork(root) as network:
                network.stop_validator(fourth)
                network.stop_validator(third)
                with self.assertRaisesRegex(NodeError, "fewer than three valid validator votes"):
                    transfer(root, "alice", "bob", 17)
                for validator in (first, second):
                    self.assertEqual(request(network.endpoints[validator], "/state")["height"], 0)

                pending, = (root / "pending").glob("*.json")
                proposal = read_json(pending)
                coordinator = Coordinator(root)
                token = coordinator.control["tokens"][first]
                before = request(network.endpoints[first], "/vote", token=token, data=proposal)

                network.stop_validator(first)
                network.start_validator(first)
                restored = request(network.endpoints[first], "/vote", token=token, data=proposal)
                self.assertEqual(restored, before)

                network.start_validator(third)
                resumed = Coordinator(root).resume(pending)
                self.assertEqual(resumed["committed_nodes"], [first, second, third])
                self.assertEqual(resumed["block_id"], block_id(proposal))
                self.assertEqual(resumed["block"]["certificate"][first], before["signatures"])

                network.start_validator(fourth)
                self.assertEqual(request(network.endpoints[fourth], "/state")["height"], 0)
                completed = Coordinator(root).resume(Path(resumed["pending_certificate"]))
                self.assertTrue(completed["delivery_complete"])
                self.assertEqual(completed["block_id"], resumed["block_id"])
                follower = request(network.endpoints[fourth], "/state")
                self.assertEqual(follower["tip"], completed["block_id"])
                self.assertEqual(follower["state"]["accounts"]["alice"]["balance"], 983)
                self.assertEqual(follower["state"]["accounts"]["bob"]["balance"], 17)

    def test_processes_retire_family_with_target_keys_absent(self):
        with tempfile.TemporaryDirectory(prefix="cryptogenesis-network-retirement-") as directory:
            root = Path(directory)
            initialize(root)
            crypto = OpenSSLCrypto()
            for identity in (*VALIDATORS, "alice"):
                path = root / "wallets" / f"{identity}.wallet.json"
                keys = load_wallet(path, crypto)
                keys.pop("ed25519")
                save_wallet(path, keys, replace=True)
            with LocalNetwork(root):
                report = retire(root, "elliptic-curve")
                self.assertTrue(report["delivery_complete"])
                transaction, = report["block"]["body"]["transactions"]
                for signatures in (*report["block"]["certificate"].values(), *transaction["approvals"].values()):
                    self.assertEqual(set(signatures), {"ml-dsa-65", "slh-dsa-sha2-128f"})
                with self.assertRaisesRegex(LedgerError, "at least two signature families"):
                    retire(root, "lattice")
                successor = transfer(root, "alice", "bob", 7)
                self.assertTrue(successor["delivery_complete"])
                ledger, _ = Coordinator(root).snapshot()
                self.assertEqual(ledger.state["accounts"]["bob"]["balance"], 7)


if __name__ == "__main__":
    unittest.main()
