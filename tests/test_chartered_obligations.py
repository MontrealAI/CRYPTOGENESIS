"""Local, financially excluded continuity trial. All signers and times are fixtures."""
from contextlib import closing
from importlib.util import find_spec
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from cryptogenesis import (archive, atomic_continuity as ac, crypto, financial_gate,
                           founder_authority as fa, history, history_renewal as renewal,
                           ledger, state_pages, wallet)
from cryptogenesis.codec import canonical, digest, loads
from qualification.live_admission import TransferQueue
from qualification.unified_rules import StandardNativeLedger
from sovereign_compute import native, native_sdk
from tests import test_chartered_test as charter


@unittest.skipUnless(find_spec("wasmtime") and sys.platform == "linux", "requires Linux and pinned Compute")
class CharteredObligations(unittest.TestCase):
    trial_type = charter.CharterTrial

    def configure_origin(self, genesis):
        pass

    def setUp(self):
        class Trial(self.trial_type):
            pass

        Trial.setUpClass()
        self.trial = Trial()
        self.trial.setUp()
        f = self.f = self.trial.f
        g = f.genesis
        g[charter.ct.FIELD].update(profile=charter.ct.EXTENDED, enforce_coverage=True)
        for name in ("worker", "reviewer", "arbiter"):
            f.keys[name] = wallet.new_keys(f.crypto, ledger.PQ_ONLY_ALGORITHMS)
            g["accounts"][name] = dict(balance=0, policy=ledger.make_policy(f.keys[name].values()))
        g["native_compute"] = dict(
            profile=native.FINANCIAL_PROFILE, base_fee=2, fuel_price=1, compile_byte_fee=2,
            batch=dict(actions=4, bytes=ledger.MAX_NATIVE_BATCH_BYTES, fuel=10, collect_ms=1000),
            storage=dict(pages=state_pages.APP_PAGE_ENVELOPE, reserved_bytes=state_pages.APP_BYTE_ENVELOPE))
        g["compute_admission"] = digest("disposable-compute-review", g["native_compute"])
        self.configure_origin(g)
        g[fa.FIELD][ac.BOOK] = Trial.fixture.make_book(ac.origin(g), "a", f.founder, 1, opening=True)
        with self.assertRaisesRegex(ledger.LedgerError, "cannot authorize financial"):
            financial_gate.verify(f.chain, self.trial.policy, {}, release_sha="", topology_sha256="",
                                  at_unix=self.trial.now)

    def job(self, actor, action, **terms):
        f = self.f
        body = f.chain.transaction("compute", actor, dict(action=action, input=terms))
        return f.spending_envelope(body, committee=False)

    def fund(self):
        t, f = self.trial, self.f
        for recipient in ("worker", "reviewer"):
            t.seal(f.spending_envelope(f.payment("founder", recipient, 100), committee=False))
        spec = digest("trial-criteria", "reconcile")
        terms = dict(worker="worker", reviewer="reviewer", arbiter="arbiter", spec=spec, expires=22)
        for job, amount in (("earned", 17), ("unused", 13)):
            t.seal(self.job("founder", "job_commission", job=job, amount=amount, **terms))
        evidence = dict(job="earned", spec=spec, evidence=digest("trial-report", "complete"))
        verdict = dict(**evidence, verdict=digest("trial-review", evidence))
        t.seal(self.job("worker", "job_submit", **evidence))
        t.seal(self.job("reviewer", "job_review", approve=True, **verdict))
        t.seal(self.job("founder", "job_accept", **verdict))
        self.assertEqual(f.chain.height, 7)
        t.reject(self.job("founder", "job_refund", job="unused"), "not eligible")

    def recover_activation(self, intent):
        # Lose the working ledger after certification but before local application.
        f = self.f
        candidate = self.trial.seal(intent, commit=False)
        message = f.chain.finality_message(candidate["body"])
        minority = {n: candidate["certificate"][n] for n in f.validators[:2]}
        incoming, = f.chain.state["validators"].keys() - set(f.validators)
        retired = f.validators[-1]
        stale = dict(candidate, certificate={**minority, retired: f.sign(retired, message)})
        sealed = canonical(dict(candidate, certificate={**minority, incoming: f.sign(incoming, message)}))
        prefix = [canonical(block) for block in f.blocks]
        with patch.object(crypto.OpenSSLCrypto, "sign", side_effect=AssertionError("reader signed")):
            restored = StandardNativeLedger(f.genesis, type(f.crypto)())
            for raw in prefix:
                restored.commit(loads(raw))
            self.assertEqual((restored.tip, restored.state_commitment()), (f.chain.tip, f.chain.state_commitment()))
            block = loads(sealed)
            with self.assertRaisesRegex(ledger.LedgerError, "distinct validator"):
                restored.commit(dict(block, certificate=minority))
            with self.assertRaisesRegex(ledger.LedgerError, "unknown validator"):
                restored.commit(stale)
            self.assertEqual(restored.state_commitment(), f.chain.state_commitment())
            restored.commit(block)
            with self.assertRaises(ledger.LedgerError):
                restored.commit(block)
            f.chain = restored
            f.blocks.append(block)

    def transitions(self):
        from tests.test_chartered_span import proposal_terms, replace_seat, span_rule

        t, f = self.trial, self.f
        opening = f.chain.state
        a, b, c, d = t.reviewers
        rules = [[a, b, dict(minimum=2, inputs=[0, 1])], span_rule(t), [b, c, dict(minimum=2, inputs=[0, 1])]]
        for revision, rule in enumerate(rules, 1):
            voters = [b, c, d] if revision == 3 else [a, b, c]
            terms = proposal_terms(t, rule, delay=7 if revision == 2 else 4)
            if revision == 3:
                t.reject(t.amendment("publish", terms), "predecessor|span")
            t.seal(t.amendment("publish", terms, voters))
            key, = t.current()["pending"]
            notice = t.current()["pending"][key]["notice"]
            t.seal(t.payment())
            self.assertEqual(t.current()["pending"][key]["notice"], notice)
            t.now = notice
            t.seal(t.amendment("ratify", key, voters))
            if revision == 2:
                prior = t.current()["pending"][key]["ratification"]["roster"]
                replace_seat(t)
                t.seal(t.amendment("ratify", key, voters))
                renewed = t.current()["pending"][key]
                self.assertEqual(renewed["notice"], notice)
                self.assertNotEqual(renewed["ratification"]["roster"], prior)
            before = f.chain.state
            intent = t.amendment("activate", key, voters)
            if revision == 2:
                self.recover_activation(intent)
            else:
                t.seal(intent)
            after = f.chain.state
            self.assertEqual(t.current()["revision"], revision)
            self.assertEqual(before["accounts"], after["accounts"])
            self.assertEqual(opening["compute"], after["compute"])
            self.assertEqual(native.locked_supply(after), 30)
            self.assertEqual(sum(a["balance"] for a in after["accounts"].values()) + 30, 10**18)

    def resolve(self, payout):
        t, f = self.trial, self.f
        self.assertEqual(f.chain.height, 24)
        t.reject(self.job("founder", "job_refund", job="earned"), "not eligible")
        for name, actor, operation, amount in (("earned", "worker", "job_settle", 17),
                                                ("unused", "founder", "job_refund", 13)):
            balance = f.chain.state["accounts"][actor]["balance"]
            tx = payout if name == "earned" else self.job(actor, operation, job=name)
            t.seal(tx)
            self.assertEqual(f.chain.state["accounts"][actor]["balance"], balance + amount - 2)
            t.reject(tx, "nonce")
            t.reject(self.job(actor, operation, job=name), "already resolved")
        self.assertEqual(native.locked_supply(f.chain.state), 0)

    def sign_checkpoint(self, statement, policy, keys):
        return history.assemble([history._sign(name, keys[name], statement, policy, self.f.crypto)
                                 for name in sorted(keys)[:policy["witness_threshold"]]])

    def checkpoint(self, path, policy, keys):
        f = self.f
        archive.write_archive(path, f.genesis, f.blocks, crypto=f.crypto)
        statement = history.create_statement(
            path, policy, history.policy_digest(policy), expected_tip=f.chain.tip,
            issued_at=self.trial.now, valid_until=self.trial.now + 60, backend=f.crypto)
        return self.sign_checkpoint(statement, policy, keys)

    def enqueue(self, journal, payment):
        with closing(TransferQueue(journal, self.f.chain, governed=True)) as queue:
            self.assertTrue(queue.admit(self.f.chain, payment)["accepted"])

    def pending(self, journal):
        with closing(TransferQueue(journal, self.f.chain, governed=True)) as queue:
            return queue.pending()

    def test_old_wallet_verifies_escrow_and_two_distinct_closures(self):
        self.fund()
        f, t = self.f, self.trial
        policy, keys = renewal._fixture_policy(f.chain.chain_id, 1, ledger.PQ_ONLY_ALGORITHMS, f.crypto)
        pin = history.policy_digest(policy)
        with TemporaryDirectory() as directory:
            root = Path(directory)
            early, final, trust = root / "early", root / "final", root / "trust"
            initial = self.checkpoint(early, policy, keys)
            old = renewal.bootstrap(trust, early, policy, pin, initial, at_unix=t.now, minimum_height=7)
            held = native_sdk.record_proof(f.chain, "jobs", "earned")
            self.assertEqual(native_sdk.verify_record_proof(
                held, old["anchor"]["state_root"], "jobs", "earned")["escrow"], 17)
            payout = self.job("worker", "job_settle", job="earned")
            payment = f.spending_envelope(f.payment("reviewer", "arbiter", 7, valid_for=25), committee=False)
            journal = root / "queue.sqlite"
            self.enqueue(journal, payment)
            self.transitions()
            before = f.chain.state
            with patch.object(f, "sign", wraps=f.sign) as calls:
                t.seal(t.office.transfer("ap", "death", "b"))
                self.assertNotIn(f.founder, [call.args[0] for call in calls.call_args_list])
            self.assertEqual(f.chain.state[fa.FIELD]["identity"], "ap")
            self.assertFalse(t.current()["coverage_gap"])
            self.assertEqual(f.chain.state["accounts"], before["accounts"])
            self.assertEqual(f.chain.state["compute"], before["compute"])
            pending = self.pending(journal)
            self.assertEqual(pending, [payment])
            t.seal(pending[0])
            self.assertEqual(self.pending(journal), [])
            self.assertEqual(f.chain.state["accounts"]["arbiter"]["balance"], 7)
            t.reject(payment, "nonce")
            self.resolve(payout)
            latest = self.checkpoint(final, policy, keys)
            rollback = self.sign_checkpoint(dict(initial["statement"], issued_at=t.now, valid_until=t.now + 60),
                                            policy, keys)
            with patch.object(crypto.OpenSSLCrypto, "sign", side_effect=AssertionError("signing during replay")):
                new = renewal.advance(trust, final, latest, at_unix=t.now)
                self.assertEqual(new["anchor"]["height"], 26)
                anchors = [old["anchor"], new["anchor"]]
                self.assertTrue(renewal.audit(trust, final, pin, required_anchors=anchors)["verified"])
                self.assertEqual(new["anchor"]["block_id"], f.chain.tip)
                self.assertEqual(new["anchor"]["state_root"], f.chain.state_commitment())
                with self.assertRaisesRegex(history.HistoryError, "rolls back"):
                    renewal.advance(trust, early, rollback, at_unix=t.now)
                self.assertEqual(renewal.retained_checkpoint(trust, at_unix=t.now)["block_id"], f.chain.tip)
                restored = t.office.replay()
                for job, status in (("earned", "settled"), ("unused", "refunded")):
                    proof = native_sdk.record_proof(restored, "jobs", job)
                    record = native_sdk.verify_record_proof(proof, new["anchor"]["state_root"], "jobs", job)
                    self.assertEqual((record["status"], record["escrow"]), (status, 0))
