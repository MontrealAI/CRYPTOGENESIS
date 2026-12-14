"""Article 19.4–7. Single-host TEST with four fsync-backed signer journals.

Only an intact, exclusive local journal at the original path is recovered.
The simulated observations and fixture keys do not prove independent custody,
offsite recovery, or liveness after irreversible loss of a signing quorum.
"""
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from cryptogenesis import (financial_gate, founder_authority as fa, ledger, node,
                           panel_recovery_test as panel)
from qualification.unified_rules import StandardNativeStore, live_intents
from tests import test_chartered_hearings as hearings, test_chartered_recovery as recovery
from tests.test_certified_time_policy import Observations


class JournalRecovery(TestCase):
    def setUp(self):
        class Hearing(hearings.DisputeReview):
            pass

        Hearing.setUpClass()
        self.case = Hearing()
        self.case.setUp()
        self.t, self.f = self.case.t, self.case.f
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.stores = {}
        self.clock = {s: Observations(self.t.now + 1) for s in self.f.validators}
        for seat in self.f.validators:
            self.open_seat(seat)

    def open_seat(self, seat):
        f = self.f
        store = StandardNativeStore(self.root / seat, f.genesis, validator=seat, crypto=f.crypto,
                                    wallet_resolver=lambda policy, retired: f.keys[seat])
        self.addCleanup(store.close)
        store.live_clock = self.clock[seat].clock
        self.stores[seat] = store
        return store

    def proposal(self, intent):
        body = self.f.chain.prepare_block([intent], timestamp=self.t.now)
        live_intents(self.f.chain, body, standard=True, governed=True)
        return body

    def collect(self, body):
        return {name: store.vote(body)["signatures"] for name, store in self.stores.items()}

    def commit(self, body, certificate):
        f = self.f
        block = dict(body=body, certificate=certificate)
        for store in self.stores.values():
            store.commit(block)
        f.chain.commit(block)
        f.blocks.append(block)
        for store in self.stores.values():
            self.assertEqual((store.ledger.tip, store.ledger.state_commitment()),
                             (f.chain.tip, f.chain.state_commitment()))
        return block

    def advance(self, intent):
        body = self.proposal(intent)
        self.commit(body, self.collect(body))

    def test_governor_repair_waits_for_original_validator_journal_and_finality(self):
        f, t = self.f, self.t
        front, _, returning, offline = f.validators
        key, act = self.case.trial.key, self.case.trial.act
        self.assertEqual(f.chain.quorum, 3)
        with self.assertRaisesRegex(ledger.LedgerError, "cannot authorize financial"):
            financial_gate.verify(f.chain, t.policy, {}, release_sha="", topology_sha256="", at_unix=t.now)

        payment = f.spending_envelope(f.payment("founder", "operator-a", 7), committee=False)
        owner = f.chain.state["accounts"]["founder"]
        self.advance(act(panel.ENROLL))
        self.advance(act(panel.HOLD))
        self.advance(act(panel.NOTICE))
        delta = t.current()["dispute"]["earliest"] - t.now
        t.now += delta
        for observation in self.clock.values():
            observation.advance(delta, delta)
        self.advance(self.case.review("appeal", [key]))
        before = f.chain.state_commitment()
        for seat in (returning, offline):
            self.stores.pop(seat).close()

        # Both institutional panels and the recipient have approved. No
        # authority, even the designated reserve, supplies a validator vote.
        install = self.proposal(act(panel.INSTALL))
        minority = self.collect(install)
        self.assertEqual(len(minority), 2)
        leader = self.stores[front]
        with self.assertRaisesRegex(ledger.LedgerError, "3 distinct validator"):
            leader.commit(dict(body=install, certificate=minority))
        reserve = f.sign("reserve0", f.chain.finality_message(install))
        with self.assertRaisesRegex(ledger.LedgerError, "unknown validator"):
            leader.commit(dict(body=install, certificate=minority | {"reserve0": reserve}))
        self.assertEqual(leader.ledger.state_commitment(), before)
        self.assertEqual(leader.ledger.state["governors"], f.genesis["governors"])

        # Restore one same-seat journal. A second writer may not open it.
        with self.assertRaisesRegex(node.NodeError, "identity does not match"):
            StandardNativeStore(self.root / returning, f.genesis, validator=offline, crypto=f.crypto)
        restored = self.open_seat(returning)
        self.assertEqual(restored.ledger.state_commitment(), before)
        with self.assertRaises(BlockingIOError):
            self.open_seat(returning)
        vote = restored.vote(install)
        self.stores.pop(returning).close()
        with patch.object(f.crypto, "sign", side_effect=AssertionError("unexpected re-sign")):
            restored = self.open_seat(returning)
            context = dict(chain_id=f.chain.chain_id, height=5, parent_hash=f.chain.tip)
            self.assertEqual(restored.pending_vote(context)["record"]["vote"], vote)
            self.assertEqual(restored.vote(install), vote)
            with self.assertRaisesRegex(node.NodeError, "durably locked"):
                restored.vote(self.proposal(payment))
        self.commit(install, minority | {returning: vote["signatures"]})
        self.assertIn("reserve0", f.chain.state["governors"])
        self.assertEqual(f.chain.state[fa.FIELD]["generation"], 1)
        f.approvals = lambda msg: {n: f.sign(n, msg) for n in ("reserve0", "governor-2", "governor-3")}
        self.advance(self.case.resolve(key, "arl", [key]))
        renew = recovery.RecoveryRenewal()
        renew.trial, renew.f = t, f
        self.advance(renew.recover())
        self.assertEqual(f.chain.state[fa.FIELD]["generation"], 2)
        self.assertEqual(f.chain.state["accounts"]["founder"], owner)
        self.assertEqual(f.chain.state["validators"], f.genesis["validators"])

        # Even after both office and governing quorum are restored, renewed
        # validator loss still prevents an independently authorized payment.
        self.stores.pop(returning).close()
        body = self.proposal(payment)
        minority = self.collect(body)
        parent = f.chain.state_commitment()
        with self.assertRaisesRegex(ledger.LedgerError, "3 distinct validator"):
            leader.commit(dict(body=body, certificate=minority))
        msg = f.chain.finality_message(body)
        for name, approval in (("reserve0", f.sign("reserve0", msg)), (f.founder, f.sign("ar", msg))):
            with self.assertRaisesRegex(ledger.LedgerError, "unknown validator"):
                leader.commit(dict(body=body, certificate=minority | {name: approval}))
        self.assertEqual(leader.ledger.state_commitment(), parent)
        self.assertEqual(leader.ledger.state["accounts"]["operator-a"]["balance"], 0)
        restored = self.open_seat(returning)
        self.assertEqual(restored.ledger.state_commitment(), parent)
        paid = self.commit(body, minority | {returning: restored.vote(body)["signatures"]})
        self.stores.pop(returning).close()
        with patch.object(f.crypto, "sign", side_effect=AssertionError("signing in recovery")):
            restored = self.open_seat(returning)
            self.assertTrue(restored.commit(paid)["already_committed"])
            # The fourth seat follows the unique certified suffix without
            # voting again or counting the recovered identity twice.
            follower = self.open_seat(offline)
            self.assertEqual(follower.ledger.state_commitment(), before)
            for block in f.blocks[4:]:
                follower.commit(block)
            for store in (follower, restored):
                self.assertEqual(store.export()["blocks"], f.blocks)
                self.assertEqual(store.ledger.state_commitment(), f.chain.state_commitment())
            self.stores.pop(returning).close()
            with closing(StandardNativeStore(self.root / returning, f.genesis, crypto=f.crypto)) as reader:
                self.assertEqual(reader.ledger.height, 8)
        self.assertEqual(f.chain.state["accounts"]["operator-a"]["balance"], 7)
        t.reject(payment, "nonce")
