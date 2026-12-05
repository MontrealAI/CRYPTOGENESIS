"""Exercise actual process loss using freshly generated dual-PQ lab keys."""

from copy import deepcopy
from hashlib import file_digest
import os
from pathlib import Path
import secrets
import signal
from tempfile import TemporaryDirectory
import unittest

from cryptogenesis import ledger, wallet
from cryptogenesis.codec import canonical
from cryptogenesis.crypto import CryptoError
from cryptogenesis.node import Store
from qualification import native_history
from qualification.distributed_peer import signed_message
from qualification.live_admission import LiveRoutes
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture


@unittest.skipUnless(os.name == "posix" and os.environ.get("CRYPTOGENESIS_CONTINUITY_LIBCRYPTO"),
                     "requires a POSIX host and the test OpenSSL 3.5+ memory backend path")
class LabContinuityTests(unittest.TestCase):
    def test_abrupt_signer_loss_resumes_the_exact_native_intent(self):
        from qualification import continuity_lab

        library = Path(os.environ["CRYPTOGENESIS_CONTINUITY_LIBCRYPTO"])
        with library.open("rb") as stream:
            pin = file_digest(stream, "sha256").hexdigest()
        backend = StandardCrypto(memory_library=library)
        with TemporaryDirectory() as directory:
            root = Path(directory)
            custody, unlock = root / "custody", root / "unlock.json"
            wallet.write_json(unlock, secrets.token_urlsafe(48))
            seats = tuple(f"validator-{index}" for index in range(4))
            governors = tuple(f"governor-{index}" for index in range(4))
            roles = ("alice", "bob", *seats, *governors)
            continuity_lab.enroll(custody, unlock, roles, library=library, library_sha256=pin)
            key_for = continuity_lab.public_handles(custody)
            handles = {role: key_for(role) for role in roles}
            policies = {role: ledger.make_policy(keys.values()) for role, keys in handles.items()}
            genesis = ledger.make_genesis({"alice": {"balance": 17, "policy": policies["alice"]},
                                           "bob": {"balance": 0, "policy": policies["bob"]}},
                                          {role: policies[role] for role in seats},
                                          name="Isolated signing continuity test", pq_only=True,
                                          native_rounds=True, sustained_rounds=True, validator_replacement=True,
                                          governors={role: policies[role] for role in governors})
            with self.assertRaisesRegex(ValueError, "valueless"):
                continuity_lab.bind(custody, {**genesis, "financial_authority": "x"})
            self.assertEqual(continuity_lab.bind(custody, genesis), continuity_lab.bind(custody, genesis))
            alternate = deepcopy(genesis)
            alternate["name"] = "Different isolated test"
            with self.assertRaisesRegex(ValueError, "different genesis"):
                continuity_lab.bind(custody, alternate)
            initial = StandardNativeLedger(genesis, backend)
            body = initial.transaction("transfer", "alice", {"to": "bob", "amount": 7})
            wire = ledger.tx_message(body)
            with continuity_lab._running(custody, unlock) as (before, live_keys):
                payer = live_keys("alice")
                signature = backend.sign(payer["ml-dsa-65"], wire)
                before.kill()
                self.assertEqual(before.wait(timeout=10), -signal.SIGKILL)
                with self.assertRaises(CryptoError):
                    backend.sign(payer["ml-dsa-65"], wire)
            other_amount = {**body, "payload": {"to": "bob", "amount": 8}}
            with continuity_lab.serving(custody, unlock) as live_keys:
                handles = {role: live_keys(role) for role in roles}
                payer = handles["alice"]
                # The second family must honor the first family's durable intent.
                with self.assertRaises(CryptoError):
                    backend.sign(payer["slh-dsa-sha2-128f"], ledger.tx_message(other_amount))
                self.assertEqual(backend.sign(payer["ml-dsa-65"], wire), signature)
                signatures = wallet.sign_message(backend, payer, wire)
                packet = ledger.envelope(body, signatures)
                proposal = initial.prepare_block([packet])
                routes = LiveRoutes(initial, governed=True)
                commitment = routes.add(proposal)
                row = {"kind": "prevote", "validator": seats[0], "round": 0, "proposal": commitment}
                vote = signed_message(routes, row)
                receipt = backend.sign(handles[seats[0]]["ml-dsa-65"], vote)
                with self.assertRaises(CryptoError):
                    backend.sign(handles["bob"]["ml-dsa-65"], wire)
            with continuity_lab.serving(custody, unlock) as live_keys:
                handles = {role: live_keys(role) for role in roles}
                payer = handles["alice"]
                self.assertEqual(backend.sign(handles[seats[0]]["ml-dsa-65"], vote), receipt)
                for field in ("proposal", "parent"):
                    altered = {**routes.body(0, "prevote", commitment), field: "a" * 96 + ":" + "b" * 96}
                    with self.assertRaises(CryptoError):
                        backend.sign(handles[seats[0]]["slh-dsa-sha2-128f"],
                                     continuity_lab.ROUND_DOMAIN + canonical(altered))
                fixture = SealingFixture(initial, seats, handles)
                fixture.include(packet)
                chain = fixture.ledger
                followup = chain.transaction("transfer", "alice", {"to": "bob", "amount": 2})
                fixture.include(ledger.envelope(followup, wallet.sign_message(backend, payer, ledger.tx_message(followup))))
                with self.assertRaises(CryptoError):
                    backend.sign(payer["ml-dsa-65"], wire)
            chain = fixture.ledger
            history = native_history.NativeHistory(genesis, initial.chain_id, lambda height: fixture.seals[height - 1])
            destination = root / "cold-observer"
            native_history.restore(history, 2, chain.tip, destination)
            observer = Store(destination, genesis, crypto=backend)
            try:
                self.assertIsNone(observer._pinned_validator)
                self.assertEqual(observer.ledger.state_commitment(), chain.state_commitment())
                self.assertEqual({name: row["balance"] for name, row in observer.ledger.state["accounts"].items()},
                                 {"alice": 8, "bob": 9})
            finally:
                observer.close()
            (custody / "signer.sqlite3").rename(custody / "retained.sqlite3")
            with self.assertRaisesRegex(ValueError, "readiness"):
                with continuity_lab.serving(custody, unlock):
                    self.fail("signer opened after the journal was moved away")
            self.assertFalse((custody / "signer.sqlite3").exists())


if __name__ == "__main__":
    unittest.main()
