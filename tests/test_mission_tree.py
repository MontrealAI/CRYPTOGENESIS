from importlib.util import find_spec
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

from cryptogenesis import backup, wallet
from cryptogenesis.codec import canonical, digest
from cryptogenesis.wallet_sdk import Vault
from qualification import public_commerce as stock
from qualification.native_history import NativeHistory
from qualification.wallet_journey import SealingFixture
from sovereign_compute import agent, economic_delegation as mandates, mission_tree as missions


@unittest.skipUnless(sys.platform == "linux" and find_spec("wasmtime"), "Linux Wasmtime isolation required")
class MissionTree(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from qualification.mission_composition_gate import material
        cls.genesis, cls.seats, cls.keys, net, cls.leaves, cls.requests = material()
        cls.base_seals, cls.base, cls.crypto = net.seals, net.ledger, net.ledger.crypto

    def setUp(self):
        self.net = SealingFixture(self.base.fork(), self.seats, self.keys)
        self.history = NativeHistory(self.genesis, self.base.chain_id,
                                    lambda h: (self.base_seals[h-1] if h <= len(self.base_seals)
                                               else self.net.seals[h-1-len(self.base_seals)]), retain_blocks=False)
        self.update()
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.journal = agent.Journal(self.directory/"plans", self.base.chain_id)
        self.addCleanup(self.journal.db.close)
        self.sub = self.branch("sub", [self.leaves[1]])
        self.root = self.branch("root", [self.leaves[0], self.sub])

    def update(self):
        self.history.advance(self.net.ledger.height, self.net.ledger.tip)

    @staticmethod
    def branch(name, children):
        return {"purpose": digest("objective", name), "budget": sum(c["budget"] for c in children),
                "children": [{"node": missions.node_id(c), "budget": c["budget"]} for c in children]}

    def charter(self, root):
        return missions.prepare(self.net.ledger, stock.BUYER, "measurements", root["purpose"], root, root["budget"], 60)

    def enroll(self, root=None):
        root = root or self.root
        statement = self.charter(root)
        sigs = wallet.sign_message(self.crypto, self.keys[stock.BUYER], missions.message(statement))
        return missions.enroll(self.journal, self.history, statement, sigs, root)["mission"]

    def refresh(self, identity):
        for node in (self.sub, *self.leaves, self.sub, self.root):
            result = missions.observe(self.journal, self.history, identity, node)
        return result

    def next_step(self, identity, i):
        return missions.advance(self.journal, self.history, identity, missions.node_id(self.leaves[i]), self.requests[i])

    def test_two_delegates_hierarchical_join_replay_and_partition(self):
        identity = self.enroll()
        with self.assertRaisesRegex(ValueError, "fully evaluated"):
            self.next_step(identity, 0)
        result = self.refresh(identity)
        self.assertEqual((result["status"], result["spent"], result["uses"]), ("active", 6, 0))
        first, second = self.next_step(identity, 0), self.next_step(identity, 1)
        self.assertNotEqual(first["actor"], second["actor"])
        old = NativeHistory(self.genesis, self.base.chain_id, lambda h: self.base_seals[h-1], retain_blocks=False)
        old.advance(self.base.height, self.base.tip)
        stock.include(self.net, self.keys, first)
        self.update()
        with self.assertRaisesRegex(ValueError, "fully evaluated"):
            self.next_step(identity, 1)
        with self.assertRaises(ValueError):
            stock.include(self.net, self.keys, second)
        self.assertEqual(missions.observe(self.journal, self.history, identity, self.root)["status"], "pending")
        with self.assertRaisesRegex(ValueError, "durable checkpoint"):
            missions.observe(self.journal, old, identity, self.root)
        self.refresh(identity)
        stock.include(self.net, self.keys, self.next_step(identity, 1))
        self.update()
        final = self.refresh(identity)
        expected = result["spent"] + 10 + 11 + first["payload"]["fee"] + second["payload"]["fee"]
        self.assertEqual((final["status"], final["uses"], final["spent"]), ("complete", 2, expected))
        self.assertEqual(self.refresh(identity), final)
        with self.assertRaisesRegex(ValueError, "fully evaluated"):
            self.next_step(identity, 0)

    def test_delegated_jobs_settle_or_refund_and_replay(self):
        from cryptogenesis import sdk
        from sovereign_compute import native_sdk

        opening_supply = sdk.native_supply(self.net.ledger)["total"]
        identity = self.enroll()
        offers = [request["quote"]["offer"] for request in self.requests]
        for index in range(len(offers)):
            self.refresh(identity)
            stock.include(self.net, self.keys, self.next_step(identity, index))
            self.update()
        self.assertEqual(self.refresh(identity)["status"], "complete")
        funded = self.net.ledger.state["compute"]["jobs"]
        for offer in offers:
            job = funded[offer["job"]]
            self.assertEqual((job["status"], job["escrow"], job["sponsor"], job["worker"], job["spec"]),
                             ("open", offer["amount"], stock.BUYER, offer["provider"], offer["spec"]))
        self.assertEqual(sdk.native_supply(self.net.ledger)["total"], opening_supply)

        # All signers and work inputs belong to the existing disposable TEST fixture.
        first, second = offers
        rows, output = stock.sample_work()
        evidence = digest("mission-test-stock-reconciliation", {"rows": rows, "output": output})
        stock.settle(self.net, self.keys, first["job"], first["provider"], stock.BUYER, first["spec"], evidence)
        self.update()
        stock.include(self.net, self.keys, native_sdk.proposal(self.net.ledger, second["provider"],
                      "job_cancel", {"job": second["job"]}))
        self.update()

        # Cold public-history replay against a separately retained fixture pin.
        # Common-control test roles are not independent production acceptance.
        pin = stock.pins(self.net.ledger)
        seals = [*self.base_seals, *self.net.seals]
        cold = NativeHistory(self.genesis, self.base.chain_id, lambda height: seals[height - 1], retain_blocks=False)
        self.addCleanup(cold.close)
        cold.advance(pin["height"], pin["tip"])
        self.assertEqual(stock.pins(cold.ledger), pin)
        self.assertEqual(sdk.native_supply(cold.ledger)["total"], opening_supply)
        resolved = cold.ledger.state["compute"]["jobs"]
        self.assertEqual((resolved[first["job"]]["status"], resolved[first["job"]]["escrow"],
                          resolved[first["job"]]["evidence"]), ("settled", 0, evidence))
        self.assertEqual((resolved[second["job"]]["status"], resolved[second["job"]]["escrow"],
                          resolved[second["job"]]["reason"]), ("refunded", 0, "worker-cancelled"))
        self.assertEqual(self.refresh(identity)["status"], "complete")
        # A fresh observer can read the already certified procurement without reopening it.
        with agent.Journal(self.directory / "plans", self.base.chain_id) as reopened:
            for node in (self.sub, *self.leaves, self.sub, self.root):
                status = missions.observe(reopened, cold, identity, node)
            self.assertEqual((status["status"], status["uses"]), ("complete", 2))

    def test_reservations_scope_and_repeated_grant_fail_closed(self):
        with self.assertRaisesRegex(ValueError, "oversubscribed"):
            self.enroll({**self.root, "budget": 120})
        duplicate = {**self.leaves[0], "purpose": digest("other-role", "same-grant")}
        bad = self.branch("duplicate", [self.leaves[0], duplicate])
        identity = self.enroll(bad)
        missions.observe(self.journal, self.history, identity, self.leaves[0])
        with self.assertRaisesRegex(ValueError, "only one leaf"):
            missions.observe(self.journal, self.history, identity, duplicate)
        self.assertEqual(missions.observe(self.journal, self.history, identity, bad)["status"], "pending")
        with self.assertRaisesRegex(ValueError, "no signed reservation"):
            missions.observe(self.journal, self.history, identity, self.leaves[1])

    def test_native_and_local_revocation_vault_and_wrong_owner(self):
        identity = self.enroll()
        self.refresh(identity)
        signatures = wallet.sign_message(self.crypto, self.keys[stock.PROCUREMENT],
                         missions.cancel_message(self.base.chain_id, identity, 1))
        with self.assertRaises(ValueError):
            missions.cancel(self.journal, self.history, identity, signatures)
        stock.include(self.net, self.keys, mandates.revoke(self.net.ledger, stock.BUYER, self.leaves[0]["grant"]))
        self.update()
        self.assertEqual(self.refresh(identity)["status"], "revoked")
        with self.assertRaisesRegex(ValueError, "fully evaluated"):
            self.next_step(identity, 1)
        phrase = "test-only owner vault passphrase"
        vault = Vault(self.directory/"vault", self.crypto)
        encrypted = backup._seal(canonical(wallet.wallet_document(self.keys[stock.BUYER])), phrase)
        vault.restore("holder", encrypted, phrase)
        reviewed = missions.cancel_review(self.net.ledger, stock.BUYER, identity)
        with self.assertRaisesRegex(ValueError, "exact reviewed"):
            vault.sign_mission_tree("holder", phrase, self.net.ledger, {**reviewed, "approval": "wrong"})
        signatures = vault.sign_mission_tree("holder", phrase, self.net.ledger, reviewed)
        self.assertEqual(missions.cancel(self.journal, self.history, identity, signatures)["status"], "cancelled")
        self.assertEqual(self.refresh(identity)["status"], "cancelled")
        with agent.Journal(self.directory/"plans", self.base.chain_id) as reopened:
            self.assertEqual(missions.observe(reopened, self.history, identity, self.root)["status"], "cancelled")

    def test_delegates_cannot_exceed_their_native_budget_from_a_larger_tree(self):
        from sovereign_compute import service_order
        identity = self.enroll()
        self.refresh(identity)
        offer = {**self.requests[0]["quote"]["offer"], "amount": 41}
        signatures = wallet.sign_message(self.crypto, self.keys[stock.PROVIDER], service_order.message("offer-v1", offer))
        with self.assertRaisesRegex(ValueError, "signed spending budget|stage spending ceiling"):
            missions.advance(self.journal, self.history, identity, missions.node_id(self.leaves[0]),
                             {"quote": {"offer": offer, "signatures": signatures}})

    def test_owner_cli_review_signature_and_journal_are_interoperable(self):
        from unittest.mock import patch
        from sovereign_compute.omega_cli import main
        root = self.directory
        paths = {"--history": root/"native", "--pins": root/"pins.json", "--input": root/"input.json",
                 "--output": root/"output.json", "--journal": root/"cli-plans"}
        wallet.write_json(paths["--history"]/"genesis.json", self.genesis)
        for n, seal in enumerate(self.base_seals, 1):
            wallet.write_json(paths["--history"]/"seals"/f"{n:08d}.json", seal)
        wallet.write_json(paths["--pins"], stock.pins(self.base))

        def call(action, data, *extra):
            wallet.write_json(paths["--input"], data, replace=True)
            paths["--output"].unlink(missing_ok=True)
            main([action, *(part for k, v in paths.items() for part in (k, str(v))), *extra])
            return wallet.read_json(paths["--output"])

        prepared = call("mission-prepare", {"owner": stock.BUYER, "reference": "cli-mission", "purpose": self.root["purpose"],
                        "root_node": self.root, "limit": self.root["budget"], "expires": 60})
        phrase = "test-only locally encrypted owner key"
        vault = Vault(root/"cli-vault", self.crypto)
        vault.restore("owner", backup._seal(canonical(wallet.wallet_document(self.keys[stock.BUYER])), phrase), phrase)
        with patch("getpass.getpass", return_value=phrase):
            signed = call("mission-sign", prepared, "--vault", str(root/"cli-vault"), "--key-name", "owner",
                          "--approval", prepared["approval"])
        receipt = call("mission-enroll", {"root_node": self.root, "statement": prepared["statement"], **signed})
        mission = receipt["mission"]
        for node in (self.sub, *self.leaves, self.sub, self.root):
            status = call("mission-observe", {"mission": mission, "node": node})
        self.assertEqual(status["status"], "active")
        proposal = call("mission-next", {"mission": mission, "leaf": missions.node_id(self.leaves[0]),
                                        "request": self.requests[0]})["proposal"]
        self.assertEqual(proposal["actor"], stock.PROCUREMENT)
        revoke = call("mission-cancel-review", {"owner": stock.BUYER, "mission": mission})
        with patch("getpass.getpass", return_value=phrase):
            signed = call("mission-sign", revoke, "--vault", str(root/"cli-vault"), "--key-name", "owner",
                          "--approval", revoke["approval"])
        self.assertEqual(call("mission-cancel", {"mission": mission, **signed})["status"], "cancelled")

    def test_leaf_must_match_actual_reserve_and_scope(self):
        leaves = [{**self.leaves[0], "budget": 79}, {**self.leaves[1], "scope": digest("other", "scope")}]
        root = self.branch("restricted", leaves)
        identity = self.enroll(root)
        for node in leaves:
            with self.assertRaisesRegex(ValueError, "reserved ceiling or permitted scope"):
                missions.observe(self.journal, self.history, identity, node)
        self.assertEqual(missions.observe(self.journal, self.history, identity, root)["status"], "pending")
