"""Live-process membership activation, retirement and successor governance."""

from pathlib import Path
import tempfile
import threading
import unittest

from cryptogenesis import archive, governance, membership, operations
from cryptogenesis.crypto import SUPPORTED_ALGORITHMS
from cryptogenesis.network import Coordinator, LocalNetwork, initialize, request
from cryptogenesis.node import NodeError, ResearchServer, Store
from cryptogenesis.wallet import read_json


class LiveMembershipTests(unittest.TestCase):
    def replacement_run(self, count):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            network_path, candidate = root / "network", root / "incoming"
            chain_id = initialize(network_path, validator_replacement=True,
                                  validator_count=count, pq_only=count == 7)
            with LocalNetwork(network_path) as network:
                old = f"validator-{count}"
                replacement = "fresh-member"
                outgoing_token = Coordinator(network_path).control["tokens"][old]
                operations.transfer(network_path, "alice", "bob", 11)
                coordinator = Coordinator(network_path)
                before, blocks = coordinator.snapshot()
                old_archive = root / "before.jsonl"
                archive.write_archive(old_archive, before.genesis, blocks)
                produced = membership.prepare(candidate, before, old, replacement)
                self.assertEqual(produced["chain_id"], chain_id)
                candidate_wallet = candidate / "wallets" / f"{replacement}.wallet.json"
                with self.assertRaisesRegex(NodeError, "install its independently pinned membership history"):
                    Store(root / "premature", before.genesis, validator=replacement)
                with self.assertRaisesRegex(NodeError, "archive does not certify this candidate"):
                    membership.install(candidate, old_archive, chain_id, before.tip)

                record = read_json(candidate / "public-request.json")
                approvals = self.fragments(before, record, network_path, before.state["validators"])
                proofs = [
                    governance.sign_request(before, record, produced["request_id"], candidate_wallet,
                                            replacement, name, purpose="proof")
                    for name in record["transaction"]["payload"]["policy"]["keys"]
                ]
                transition = governance.combine_fragments(before, record, produced["request_id"], approvals + proofs)
                receipt = coordinator.submit(transition)
                self.assertGreaterEqual(len(receipt["certificate_validators"]), before.quorum)
                self.assertNotIn(replacement, receipt["certificate_validators"])
                self.assertNotIn(old, receipt["committed_nodes"])
                self.assertFalse(receipt["delivery_complete"])

                admitted, history = coordinator.snapshot()
                self.assertEqual(admitted.state["epoch"], 1)
                self.assertEqual(admitted.validator_count, count)
                self.assertIn(replacement, admitted.state["validators"])
                self.assertNotIn(old, admitted.state["validators"])
                self.assertIn(old, admitted.state["retired_validators"])
                self.assertEqual(admitted.state["accounts"], before.state["accounts"])
                admitted_path = root / "after.jsonl"
                archive.write_archive(admitted_path, admitted.genesis, history)
                with self.assertRaises(ValueError):
                    membership.install(candidate, admitted_path, chain_id, before.tip)
                installed = membership.install(candidate, admitted_path, chain_id, admitted.tip)
                self.assertEqual(installed["height"], receipt["height"])
                self.assertEqual(membership.install(candidate, admitted_path, chain_id, admitted.tip), installed)
                membership.attach_loopback(network_path, candidate, admitted_path, chain_id, admitted.tip)
                network.start_validator(replacement)
                self.assertEqual(request(network.endpoints[replacement], "/state")["validator_membership"], "active")
                self.assertFalse((network_path / "wallets" / f"{replacement}.wallet.json").exists())
                self.assertEqual(read_json(network_path / "membership-checkpoint.json")["block_id"], admitted.tip)
                incoming_token = Coordinator(network_path).control["tokens"][replacement]
                with self.assertRaises(NodeError):
                    request(network.endpoints[replacement], "/vote", token=incoming_token, data=receipt["block"]["body"])

                # Remove exactly enough active incumbents that the successor
                # can reach quorum only with the installed replacement.
                remaining = sorted(set(admitted.state["validators"]) - {replacement})
                for role in remaining[:len(remaining) - (admitted.quorum - 1)]:
                    network.stop_validator(role)
                transferred = operations.transfer(network_path, "alice", "bob", 9)
                self.assertEqual(len(transferred["certificate_validators"]), admitted.quorum)
                self.assertIn(replacement, transferred["certificate_validators"])
                self.assertNotIn(old, transferred["certificate_validators"])
                retired_endpoint = network.endpoints[old]
                self.assertEqual(request(retired_endpoint, "/state")["validator_membership"], "retired-read-only")
                self.assertEqual(request(retired_endpoint, "/blocks/1"), history[0])
                with self.assertRaises(NodeError):
                    request(retired_endpoint, "/commit", token=outgoing_token, data=transferred["block"])
                with self.assertRaises(NodeError):
                    request(retired_endpoint, "/vote", token=outgoing_token, data=transferred["block"]["body"])

                network.stop_validator(replacement)
                network.start_validator(replacement)
                self.assertEqual(request(network.endpoints[replacement], "/state")["height"], transferred["height"])
                network.stop_validator(old)
                old_wallet = network_path / "wallets" / f"{old}.wallet.json"
                old_wallet.rename(root / "retired-credentials-not-mounted")
                network.start_validator(old)
                self.assertEqual(request(network.endpoints[old], "/state")["height"], receipt["height"])

                final, blocks = coordinator.snapshot()
                if count == 4:
                    next_request = governance.prepare_request(final, "retire_family", {"family": "elliptic-curve"})
                    new_approvals = self.fragments(final, next_request, network_path,
                                                   transferred["certificate_validators"],
                                                   alternate={replacement: candidate_wallet})
                    proposed = governance.combine_fragments(final, next_request,
                                                           governance.inspect_request(final, next_request)["request_id"],
                                                           new_approvals)
                    successor = coordinator.submit(proposed)
                    self.assertIn(replacement, successor["certificate_validators"])
                    self.assertIn(replacement, successor["block"]["body"]["transactions"][0]["approvals"])
                    self.assertNotIn(old, successor["block"]["body"]["transactions"][0]["approvals"])
                    final, blocks = coordinator.snapshot()
                    self.assertEqual(final.state["retired_families"], ["elliptic-curve"])
                saved = root / "final.jsonl"
                archive.write_archive(saved, final.genesis, blocks)
                replay = archive.verify_archive(saved, expected_chain_id=chain_id, expected_tip=final.tip)
                self.assertEqual(replay.state["accounts"]["bob"]["balance"], 20)
                self.assertEqual(replay.state, final.state)
                with self.assertRaisesRegex(NodeError, "requires a certified retired validator"):
                    membership.decommission_loopback(network_path, replacement, saved, chain_id, final.tip)
                decommissioned = membership.decommission_loopback(network_path, old, saved, chain_id, final.tip)
                self.assertEqual(decommissioned["decommissioned_at"]["block_id"], final.tip)
                self.assertIn(old, read_json(network_path / "endpoints.json"))
                self.assertNotIn(old, Coordinator(network_path).endpoints())
                self.assertNotIn(old, read_json(network_path / "control.json")["tokens"])
                self.assertEqual(request(network.endpoints[old], "/state")["validator_membership"], "retired-read-only")
                self.assertEqual(membership.decommission_loopback(network_path, old, saved, chain_id, final.tip),
                                 decommissioned)

            old_store = network_path / "nodes" / old
            parked = root / "standalone-archive"
            old_store.rename(parked)
            self.assertFalse(old_store.exists())
            with LocalNetwork(network_path) as restarted:
                self.assertEqual(set(restarted.processes), set(final.state["validators"]))
                self.assertEqual(request(restarted.endpoints[replacement], "/state")["tip"], final.tip)
                completed = operations.transfer(network_path, "alice", "bob", 1)
                self.assertEqual(set(completed["committed_nodes"]), set(final.state["validators"]))
                self.assertGreaterEqual(len(completed["certificate_validators"]), final.quorum)
                self.assertIn(replacement, completed["certificate_validators"])
                self.assertFalse(old_store.exists())
            with self.subTest(retired_history=True):
                retained = Store(parked, final.genesis, validator=old)
                try:
                    self.assertEqual(retained.status()["validator_membership"], "retired-read-only")
                    self.assertEqual(retained.block(1), history[0])
                    with self.assertRaises(NodeError):
                        retained.commit(completed["block"])
                    with ResearchServer(("127.0.0.1", 0), retained, outgoing_token, read_only=True) as server:
                        server.timeout = 5
                        observer = threading.Thread(target=server.handle_request)
                        observer.start()
                        try:
                            self.assertEqual(request(f"http://127.0.0.1:{server.server_port}", "/blocks/1"), history[0])
                        finally:
                            observer.join(timeout=5)
                finally:
                    retained.close()

    @staticmethod
    def fragments(chain, request_body, network, roles, *, alternate=None):
        inspected = governance.inspect_request(chain, request_body)
        return [
            governance.sign_request(chain, request_body, inspected["request_id"],
                                    (alternate or {}).get(role, network / "wallets" / f"{role}.wallet.json"),
                                    role, name)
            for role in roles for name in inspected["validators"][role]["keys"]
            if name in chain.active_algorithms
            and name not in {algorithm for algorithm, spec in SUPPORTED_ALGORITHMS.items()
                             if spec.family in inspected["excluded_families"]}
        ]

    def test_four_process_handoff_and_fresh_governance(self):
        self.replacement_run(4)

    def test_seven_process_pq_handoff_with_outages(self):
        self.replacement_run(7)

    def test_legacy_genesis_does_not_start_an_extra_signer(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            initialize(root)
            chain = read_json(root / "genesis.json")
            self.assertNotIn("validator_membership", chain)
            with self.assertRaises(NodeError):
                LocalNetwork(root).start_validator("unregistered")


if __name__ == "__main__":
    unittest.main()
