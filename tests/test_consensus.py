import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cryptogenesis import client, codec, crypto, testnet
from cryptogenesis.consensus import ConsensusError, Protocol, PROPOSAL, VOTE
from cryptogenesis.node import Node, RequestFailure


class ConsensusTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.validators = {f"v{index}": crypto.generate() for index in range(1, 5)}
        cls.council = crypto.generate()
        cls.alice = crypto.generate()
        cls.bob = crypto.generate()
        cls.genesis = {
            "network": "certificate-test",
            "validators": {name: keys[0] for name, keys in cls.validators.items()},
            "council": cls.council[0],
            "accounts": {
                "alice": {"balance": 30, "keys": cls.alice[0]},
                "bob": {"balance": 0, "keys": cls.bob[0]},
            },
        }
        cls.protocol = Protocol(cls.genesis)
        cls.peers = {
            name: f"http://127.0.0.1:{38000 + index}"
            for index, name in enumerate(cls.validators)
        }

    def candidate(self, amount=3):
        transaction = client.transfer(self.protocol.initial, self.alice[1], "alice", "bob", amount)
        return self.protocol.candidate(1, self.protocol.chain, self.protocol.initial, transaction)[0]

    def validator_signature(self, domain, validator, block, families=crypto.ALGORITHMS[:2]):
        return crypto.sign(
            self.validators[validator][1],
            self.protocol.signing_message(domain, validator, block),
            families,
        )

    def proposal(self, block, families=crypto.ALGORITHMS[:2]):
        return {"block": block, "proposal": self.validator_signature(PROPOSAL, "v1", block, families)}

    def certificate(self, block):
        return self.proposal(block) | {
            "votes": {
                name: self.validator_signature(VOTE, name, block)
                for name in ("v1", "v2", "v3")
            }
        }

    def open_node(self, database, name="v2"):
        return Node(self.genesis, self.peers, name, self.validators[name][1], database)

    def test_certificate_replays_from_authenticated_parent(self):
        block = self.candidate()
        certificate = self.certificate(block)
        state = self.protocol.validate_certificate(1, self.protocol.chain, self.protocol.initial, certificate)
        self.assertEqual(state["accounts"]["bob"]["balance"], 3)
        self.assertEqual(codec.digest(state), block["state_root"])
        with self.assertRaises(ConsensusError):
            self.protocol.validate_certificate(1, "0" * 64, self.protocol.initial, certificate)

    def test_certificate_requires_distinct_authenticated_quorum(self):
        block = self.candidate()
        certificate = self.certificate(block)
        del certificate["votes"]["v3"]
        with self.assertRaises(ConsensusError):
            self.protocol.validate_certificate(1, self.protocol.chain, self.protocol.initial, certificate)
        certificate["votes"]["v3"] = certificate["votes"]["v2"]
        with self.assertRaises(ConsensusError):
            self.protocol.validate_certificate(1, self.protocol.chain, self.protocol.initial, certificate)

    def test_retirement_certificate_uses_prospective_survivors(self):
        old, *survivors = crypto.ALGORITHMS
        state = self.protocol.initial
        body = client.action_body(state, "retire", nonce=0, algorithm=old)
        transaction = client.envelope(body, self.council[1], survivors)
        block, updated = self.protocol.candidate(1, self.protocol.chain, state, transaction)

        with self.assertRaises(ConsensusError):
            self.protocol.check_proposal(1, self.protocol.chain, state, self.proposal(block))
        accepted = self.protocol.check_proposal(
            1, self.protocol.chain, state, self.proposal(block, survivors)
        )
        self.assertEqual(accepted, updated)
        self.assertEqual(accepted["active"], survivors)

    def test_durable_vote_lock_survives_restart(self):
        selected = self.proposal(self.candidate())
        alternative = self.proposal(self.candidate(amount=4))
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory, "v2.sqlite")
            voter = self.open_node(database)
            voter.vote(selected)
            voter.db.close()

            restored = self.open_node(database)
            try:
                restored.vote(selected)
                with self.assertRaisesRegex(RequestFailure, "already locked"):
                    restored.vote(alternative)
                self.assertEqual(restored.status()["height"], 0)
                record = restored.commit(self.certificate(selected["block"]))
                self.assertEqual(record["height"], 1)
            finally:
                restored.db.close()

    def test_restart_rejects_stored_state_that_disagrees_with_certificate(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory, "v2.sqlite")
            voter = self.open_node(database)
            record = voter.commit(self.certificate(self.candidate()))
            voter.db.execute(
                "UPDATE blocks SET state = ? WHERE height = ?",
                (codec.canonical(self.protocol.initial), record["height"]),
            )
            voter.db.close()
            with self.assertRaisesRegex(ConsensusError, "differs from authenticated replay"):
                self.open_node(database)

    def test_quorum_interruption_retains_pending_block_for_resigned_retry(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory, "v1.sqlite")
            proposer = self.open_node(database, "v1")
            original = self.candidate()["transaction"]
            try:
                with patch.object(proposer, "collect_vote", side_effect=lambda name, *_: (name, None)):
                    with self.assertRaisesRegex(RequestFailure, "quorum unavailable"):
                        proposer.submit(original)
                self.assertEqual(proposer.status()["height"], 0)
                expected = codec.digest(proposer.pending_block(1))
            finally:
                proposer.db.close()

            restarted = self.open_node(database, "v1")
            try:
                with self.assertRaisesRegex(RequestFailure, "retry the pending transaction"):
                    restarted.submit(self.candidate(amount=4)["transaction"])

                # This differs deterministically from the default signature set.
                renewed = client.envelope(
                    original["body"], self.alice[1], crypto.ALGORITHMS[1:]
                )
                with patch.object(
                    restarted, "collect_vote",
                    side_effect=lambda name, proposal, *_: (
                        name, self.validator_signature(VOTE, name, proposal["block"])
                    ),
                ), patch.object(restarted, "announce_commit"):
                    record = restarted.submit(renewed)
                self.assertEqual(record["head"], expected)
                self.assertEqual(restarted.submit(original), record)
            finally:
                restarted.db.close()

    def test_four_processes_halt_without_quorum_and_resume_after_restart(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, "quorum")
            testnet.initialize(path)
            with testnet.Testnet(path) as network:
                network.stop("v4")
                network.stop("v3")
                current = network.status()
                signed = client.transfer(current["state"], network.keys("alice"), "alice", "bob", 5)

                with self.assertRaises(client.RPCError) as rejection:
                    network.submit(signed)
                self.assertEqual(rejection.exception.status, 503)
                self.assertEqual(network.status("v1")["height"], 0)
                self.assertEqual(network.status("v2")["height"], 0)

                network.stop("v1")
                network.start("v1")
                network.start("v3")
                finalized = network.submit(signed)
                self.assertEqual(finalized["height"], 1)
                self.assertEqual(finalized["state"]["accounts"]["bob"]["balance"], 5)

                network.start("v4")
                network.wait(lambda: network.converged(1))


if __name__ == "__main__":
    unittest.main()
