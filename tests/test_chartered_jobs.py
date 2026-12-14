"""Disposable TEST only. Exercise real native escrows across successive rule changes."""
from contextlib import closing
from copy import deepcopy
from importlib.util import find_spec
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from cryptogenesis import (atomic_continuity as ac, chartered_test as ct, codec, crypto, financial_gate,
                           founder_authority as fa, ledger, state_pages, wallet)
from qualification import production_profile
from qualification.live_admission import TransferQueue
from qualification.unified_rules import StandardNativeLedger
from sovereign_compute import native
from tests import test_chartered_test as charter
from tests.test_chartered_wallet import ReturningWallet


@unittest.skipUnless(sys.platform == "linux" and find_spec("wasmtime"), "strict Compute requires Linux and Wasmtime")
class CharterJobs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        class JobTrial(charter.CharterTrial):
            pass

        cls.trial = JobTrial
        JobTrial.setUpClass()
        office = JobTrial.fixture
        f, g = office.source, office.genesis
        g[ct.FIELD]["enforce_coverage"] = True
        for name in ("worker", "reviewer", "arbiter"):
            f.keys[name] = wallet.new_keys(f.crypto, ledger.PQ_ONLY_ALGORITHMS)
            g["accounts"][name] = dict(balance=0, policy=ledger.make_policy(f.keys[name].values()))
        reviewers = {role: ledger.make_policy(wallet.new_keys(f.crypto, ledger.PQ_ONLY_ALGORITHMS).values())
                     for role in production_profile.ROLES["execution"]}
        g["compute_admission"] = production_profile.reviewer_pin(
            dict(schema=production_profile.POLICY, scope="execution", reviewers=reviewers))
        g["native_compute"] = dict(profile=native.FINANCIAL_PROFILE, base_fee=2, fuel_price=1, compile_byte_fee=2,
                                   batch=dict(actions=4, bytes=ledger.MAX_NATIVE_BATCH_BYTES, fuel=10, collect_ms=1000),
                                   storage=dict(pages=state_pages.APP_PAGE_ENVELOPE,
                                                reserved_bytes=state_pages.APP_BYTE_ENVELOPE))
        g[fa.FIELD][ac.BOOK] = office.make_book(ac.origin(g), "a", f.founder, 1, opening=True)

    def setUp(self):
        self.t = self.trial()
        self.t.setUp()
        self.f = self.t.f

    def compute(self, actor, action, **terms):
        body = self.f.chain.transaction("compute", actor, dict(action=action, input=terms))
        return self.f.spending_envelope(body, committee=False)

    def replay(self):
        f = self.f
        with patch.object(crypto.OpenSSLCrypto, "sign", side_effect=AssertionError("replay signed")):
            cold = StandardNativeLedger(deepcopy(f.genesis), type(f.crypto)())
            for block in f.blocks:
                cold.commit(block)
            self.assertEqual((cold.tip, cold.state_commitment()), (f.chain.tip, f.chain.state_commitment()))
            f.chain = cold
        state = cold.state
        self.assertEqual(10**18, sum(r["balance"] for r in state["accounts"].values()) + native.locked_supply(state))

    def test_review_pin_and_financial_exclusion(self):
        g = self.f.genesis
        with self.assertRaisesRegex(ledger.LedgerError, "distinct core Compute review"):
            StandardNativeLedger(dict(g, compute_admission=g["financial_authority"]), self.f.crypto)
        with self.assertRaisesRegex(ledger.LedgerError, "valueless sustained native Compute"):
            StandardNativeLedger({k: v for k, v in g.items() if k != "compute_admission"}, self.f.crypto)
        with self.assertRaisesRegex(ledger.LedgerError, "cannot authorize financial"):
            financial_gate.verify(self.f.chain, self.t.policy, {}, release_sha="", topology_sha256="", at_unix=self.t.now)

    def test_accepted_liability_and_refund_across_three_changes(self):
        f, t = self.f, self.t
        for recipient in ("worker", "reviewer"):
            t.seal(f.spending_envelope(f.payment("founder", recipient, 100), committee=False))
        spec = codec.digest("test", "delivery terms")
        for name, amount in (("earned", 20), ("unused", 13)):
            t.seal(self.compute("founder", "job_commission", job=name, amount=amount, worker="worker",
                                reviewer="reviewer", arbiter="arbiter", expires=14, spec=spec))
        claim = dict(job="earned", spec=spec, evidence=codec.digest("test", "delivery"))
        t.seal(self.compute("worker", "job_submit", **claim))
        verdict = dict(**claim, verdict=codec.digest("test", "verified delivery"))
        t.seal(self.compute("reviewer", "job_review", **verdict, approve=True))
        t.seal(self.compute("founder", "job_accept", **verdict))
        original = f.chain.state
        returning = ReturningWallet(f.chain, t.now)
        self.assertEqual(33, native.locked_supply(original))
        # Durable local intake reserves a nonce, not a balance or a cross-domain entitlement.
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        journal = Path(folder.name) / "intake.sqlite"
        payment = f.spending_envelope(f.payment("founder", "arbiter", 7, valid_for=25), committee=False)
        with closing(TransferQueue(journal, f.chain, governed=True)) as queue:
            admission = queue.admit(f.chain, payment)
            self.assertTrue(admission["accepted"])
            self.assertFalse(admission["duplicate"])
        a, b, c, d = t.reviewers
        rules = [[a, b, dict(minimum=2, inputs=[0, 1])],
                 [a, b, d, dict(minimum=1, inputs=[0, 1]), dict(minimum=2, inputs=[2, 3])],
                 [b, c, dict(minimum=2, inputs=[0, 1])]]
        for n, rule in enumerate(rules):
            voters = (a, b, c) if n < 2 else (b, c, d)
            terms = t.terms(rule, delay=3)
            if n == 2:
                t.reject(t.amendment("publish", terms), "predecessor reviewer")
            t.seal(t.amendment("publish", terms, voters))
            key, = t.current()["pending"]
            t.now = t.current()["pending"][key]["notice"]
            t.seal(t.amendment("ratify", key, voters))
            tx = t.amendment("activate", key, voters)
            if n == 0:
                f.chain.prepare_block([tx], timestamp=t.now)
                self.replay()  # No certificate. Discard the draft.
            block = t.seal(tx, commit=False)
            if n == 1:
                self.replay()  # A certificate exists but the local state is behind.
            with closing(TransferQueue(journal, f.chain, governed=True)) as queue:
                self.assertEqual([payment], queue.pending())
                self.assertEqual(dict(admission, duplicate=True), queue.admit(f.chain, payment))
            self.assertEqual(n, t.current()["revision"])
            f.chain.commit(block)
            f.blocks.append(block)
            self.assertEqual(n + 1, t.current()["revision"])
            self.assertEqual(rule, t.current()["procedure"])
            self.assertFalse(t.current()["coverage_gap"])
            self.assertEqual(original["accounts"], f.chain.state["accounts"])
            self.assertEqual(original["compute"], f.chain.state["compute"])
        # The successor assumes office without the holder or private owner's keys.
        # Neither a vested worker claim nor an expired refund belongs to the office.
        with patch.object(f, "sign", wraps=f.sign) as signatures:
            t.seal(t.office.transfer("ap", "death", "b"))
            self.assertEqual("ap", f.chain.state[fa.FIELD]["identity"])
            self.assertFalse(t.current()["coverage_gap"])
            self.assertEqual(rules[-1], t.current()["procedure"])
            self.assertEqual(original["accounts"], f.chain.state["accounts"])
            self.assertEqual(original["compute"], f.chain.state["compute"])
            with closing(TransferQueue(journal, f.chain, governed=True)) as queue:
                item, = queue.pending()
                t.seal(item)
            with closing(TransferQueue(journal, f.chain, governed=True)) as queue:
                self.assertEqual([], queue.pending())
            t.reject(payment, "stale account nonce")
            t.seal(self.compute("worker", "job_settle", job="earned"))
            t.seal(self.compute("worker", "job_refund", job="unused"))
            for call in signatures.call_args_list:
                self.assertNotIn(call.args[0], {f.founder, "founder"})
        t.reject(f.control(dict(decision="resume"), signed_by=f.founder), "signature")
        for name, action in (("earned", "job_settle"), ("unused", "job_refund")):
            t.reject(self.compute("worker", action, job=name), "already resolved")
        self.replay()
        terminal = f.chain.state
        self.assertEqual(0, native.locked_supply(terminal))
        jobs = terminal["compute"]["jobs"]
        self.assertEqual(("settled", "refunded"), (jobs["earned"]["status"], jobs["unused"]["status"]))
        for role, delta in (("worker", 20 - 2 - 2), ("founder", 13 - 7 - 9), ("arbiter", 7)):
            self.assertEqual(delta, terminal["accounts"][role]["balance"] - original["accounts"][role]["balance"])
        returning.verify(self, f, t.now)
