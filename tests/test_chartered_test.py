"""No live credentials, finance, external evidence or independent clocks."""
from copy import deepcopy
from unittest import TestCase

from cryptogenesis import (atomic_continuity as ac, chartered_test as ct, codec, financial_gate,
                           founder_authority as fa, founder_continuity as fc, ledger, wallet)
from qualification.live_admission import _wire_intent
from qualification.unified_rules import live_intents
from tests import test_atomic_continuity as fixtures


class CharterTrial(TestCase):
    reviewers = ("reader-a", "reader-b", "reader-c", "reader-d")
    anchor = 1_800_000_000

    @classmethod
    def setUpClass(cls):
        class TrialOffice(fixtures.AtomicOffice):
            pass
        cls.fixture = TrialOffice
        TrialOffice.setUpClass()
        f = TrialOffice.source
        for name in cls.reviewers:
            f.keys[name] = wallet.new_keys(f.crypto, ledger.PQ_ONLY_ALGORITHMS)
        cls.policy = dict(schema=financial_gate.DYNASTY_POLICY,
                          authorities={n: ledger.make_policy(f.keys[n].values()) for n in cls.reviewers})
        g = TrialOffice.genesis
        g["financial_authority"] = financial_gate.policy_pin(cls.policy)
        g["certified_time"] = dict(anchor=cls.anchor, max_clock_error=1, max_staleness=5)
        g[ct.FIELD] = dict(minimum_heights=2, minimum_seconds=10, legal_expiry=cls.anchor + 365 * ct.DAY)
        g[fa.FIELD][ac.BOOK] = TrialOffice.make_book(ac.origin(g), "a", f.founder, 1, opening=True)

    def setUp(self):
        self.office = self.fixture()
        self.office.setUp()
        self.f = self.office.f
        self.now = self.anchor

    def current(self):
        return self.f.chain.state[fa.FIELD][fc.FIELD]

    def seal(self, intent, *, commit=True):
        f = self.f
        _wire_intent(intent, governed=True, standard=True)
        proposal = f.chain.prepare_block([intent], timestamp=self.now)
        live_intents(f.chain, proposal, standard=True, governed=True)
        msg = f.chain.finality_message(proposal)
        block = dict(body=proposal, certificate={n: f.sign(n, msg) for n in f.validators[:f.chain.quorum]})
        if commit:
            f.chain.commit(block)
            f.blocks.append(block)
        return block

    def payment(self):
        return self.f.spending_envelope(self.f.payment(source="founder", amount=1), committee=False)

    def reject(self, intent, reason):
        before = self.f.chain.state_commitment()
        with self.assertRaisesRegex(ledger.LedgerError, reason):
            self.f.chain.prepare_block([intent], timestamp=self.now)
        self.assertEqual(before, self.f.chain.state_commitment())

    def amendment(self, phase, proposal, voters=None):
        f, c = self.f, self.current()
        names = dict(governors=sorted(f.governors[:3]), reviewers=sorted(voters or self.reviewers[:3]),
                     participants=sorted(f.validators[:3]))
        payload = dict(decision="amend_continuity", parent=f.chain.tip, state_root=f.chain.state_commitment(),
                       predecessor=c["instrument"], revision=c["revision"] + 1, phase=phase,
                       proposal=proposal, signers=names, evidence=f.evidence)
        body = f.chain.transaction(fa.KIND, f.founder, payload, valid_for=1)
        proof = {"policy": self.policy}
        for role in ("participants", "reviewers"):
            proof[role] = {n: f.sign(n, ac.amendment_message(body, role)) for n in names[role]}
        return ledger.envelope(body, f.sign(f.founder, fa.message(body)), proof, f.approvals(fa.message(body)))

    def terms(self, rule, delay=4):
        return dict(procedure=rule, activation=self.f.chain.height + delay,
                    **{key: codec.digest("trial-" + key, rule) for key in ct.BINDINGS})

    def test_two_rules_then_discriminating_third_and_cold_replay(self):
        a, b, c, d = self.reviewers
        # First require a AND b. Then require (a AND d) OR (b AND d).
        rules = [[a, b, dict(minimum=2, inputs=[0, 1])],
                 [a, b, d, dict(minimum=2, inputs=[0, 2]), dict(minimum=2, inputs=[1, 2]),
                  dict(minimum=1, inputs=[3, 4])],
                 [b, c, dict(minimum=2, inputs=[0, 1])]]
        f = self.f
        for n, rule in enumerate(rules):
            voters = [b, c, d] if n == 2 else [a, b, c]
            terms = self.terms(rule)
            if n == 2:
                ct._predicate(rules[0], self.reviewers, [a, b, c])
                with self.assertRaisesRegex(ledger.LedgerError, "predecessor reviewer"):
                    ct._predicate(rules[0], self.reviewers, voters)
                self.reject(self.amendment("publish", terms), "predecessor reviewer")
            self.seal(self.amendment("publish", terms, voters))
            key, = self.current()["pending"]
            self.seal(self.payment())
            self.now = self.current()["pending"][key]["notice"] - 1
            self.reject(self.amendment("ratify", key, voters), "fourteen")
            self.now += 1
            self.seal(self.amendment("ratify", key, voters))
            self.assertEqual(n, self.current()["revision"])
            tx = self.amendment("activate", key, voters)
            bad = deepcopy(tx)
            bad["signatures"] = {}
            self.reject(bad, "signature")
            sealed = self.seal(tx, commit=False)
            f.chain = self.office.replay()
            self.assertEqual(n, self.current()["revision"])
            f.chain.commit(sealed)
            f.blocks.append(sealed)
            self.assertEqual(n + 1, self.current()["revision"])
            self.assertEqual(rule, self.current()["procedure"])
            with self.assertRaises(ledger.LedgerError):
                f.chain.commit(sealed)
        f.chain = self.office.replay()
        self.assertEqual(3, self.current()["revision"])
        self.assertFalse(self.current()["pending"])
        self.assertEqual(12, f.chain.height)

    def test_withdrawal_expiry_suspension_and_unknown_rule(self):
        a, b, *_ = self.reviewers
        self.reject(self.amendment("publish", self.terms([a, dict(minimum=1, inputs=[1])])), "earlier inputs")
        for status in ("withdrawn", "expired", "invalidated"):
            self.seal(self.amendment("publish", self.terms([a], 3)))
            key, = self.current()["pending"]
            self.now = self.current()["pending"][key]["notice"]
            self.seal(self.amendment("ratify", key))
            if status == "withdrawn":
                self.seal(self.amendment("withdraw", key))
            elif status == "expired":
                self.reject(self.amendment("activate", key, self.reviewers[1:]), "predecessor|ratification")
                self.seal(self.payment())
                self.seal(self.payment())
            else:
                self.seal(self.f.control(dict(decision="suspend")))
            self.assertEqual(status, self.current()["last_disposition"]["status"])
            self.assertFalse(self.current()["pending"])
            self.assertEqual(0, self.current()["revision"])
        self.office.replay()

    def dispute(self):
        f = self.f
        key = self.office.find(f.founder)
        event = "credential-loss"
        self.seal(f.continuity_decision(fc.HOLD, key, "arw", case=None, event=event))
        case = self.current()["dispute"]["case"]
        self.seal(f.continuity_decision(fc.RESOLVE, key, "arl", case=case, upheld=[key]))
        return key, event

    def short_book(self):
        # Use actual accepted last-height plans, no mutation of certified state.
        g = self.f.genesis
        book = g[fa.FIELD][ac.BOOK]
        book["plans"][2]["through_height"] = 1
        root = ac.challenge(ac.origin(g), book["plans"])
        f = self.f
        for i, key in enumerate(("ap", "aa", "ar", "as")):
            m = ac.message(root, "accept", i)
            book["acceptances"][i] = dict(recipient=f.sign(key, m), witness=f.sign(key+"w", m),
                                          post_window_witness=f.sign(key+"l", m))
        book.update(holder=f.sign(f.founder, ac.message(root, "holder")),
                    governors=f.approvals(ac.message(root, "governors")))

    def test_last_height_recovery_requires_original_witness_and_possession(self):
        self.short_book()
        key, event = self.dispute()
        f = self.f
        self.reject(f.activate_designation(key, "arl", "ar", event=event), "signature")
        self.reject(f.activate_designation(key, "arw", "aa", event=event), "signature|possession")
        self.seal(self.payment())
        self.now += 10
        self.seal(f.activate_designation(key, "arw", "ar", event=event))
        self.assertEqual(2, f.chain.state[fa.FIELD]["generation"])
        self.assertTrue(self.current()["coverage_gap"])
        self.reject(f.control(dict(decision="resume"), signed_by="ar"), "restore continuity")
        self.seal(self.office.transfer("ap", "death", "b"))
        self.assertFalse(self.current()["coverage_gap"])
        self.office.replay()

    def test_unrelated_block_closes_once_without_activation(self):
        self.short_book()
        key, event = self.dispute()
        self.seal(self.payment())
        self.seal(self.payment())
        self.assertIsNone(self.current()["windows"][key + "/" + event]["closed"])
        self.now += 10
        self.seal(self.payment())
        self.assertEqual(5, self.current()["windows"][key + "/" + event]["closed"])
        self.reject(self.f.activate_designation(key, "arw", "ar", event=event), "opportunity closed")
        self.now -= 1
        self.reject(self.payment(), "backward")
        self.office.replay()

    def test_denial_cannot_be_reopened_and_legal_expiry_controls(self):
        f = self.f
        key = self.office.find("ap")
        event = "death"
        self.seal(f.continuity_decision(fc.HOLD, key, "apw", case=None, event=event))
        case = self.current()["dispute"]["case"]
        self.seal(f.continuity_decision(fc.RESOLVE, self.office.find("aa"), "aaw", case=case, upheld=[]))
        self.reject(f.continuity_decision(fc.HOLD, key, "apw", case=None, event=event), "pause already")
        self.reject(self.office.transfer("ap", event, "g"), "opportunity closed")
        self.now = f.genesis[ct.FIELD]["legal_expiry"]
        self.reject(self.office.transfer("aa", event, "h"), "legal deadline")
        self.office.replay()

    def test_competing_proposals_retire_and_old_assent_cannot_activate(self):
        f = self.f
        self.seal(self.amendment("publish", self.terms(["reader-a"], 4)))
        first, = self.current()["pending"]
        self.seal(self.amendment("publish", self.terms(["reader-b"], 3)))
        self.now = self.current()["pending"][first]["notice"]
        self.seal(self.amendment("ratify", first))
        stale = self.amendment("activate", first)
        self.seal(self.office.transfer("ap", "death", "u"))
        self.assertFalse(self.current()["pending"])
        self.reject(stale, "stale|expired|holder|nonce|validity")
        self.assertEqual(0, self.current()["revision"])
        self.office.replay()

    def test_financial_admission_and_missing_time_refused(self):
        f = self.f
        with self.assertRaisesRegex(ledger.LedgerError, "cannot authorize financial"):
            financial_gate.verify(f.chain, self.policy, {}, release_sha="", topology_sha256="", at_unix=self.now)
        with self.assertRaisesRegex(ledger.LedgerError, "timestamp"):
            f.chain.prepare_block([self.payment()])
