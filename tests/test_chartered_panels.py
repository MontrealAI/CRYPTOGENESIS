"""Disposable loss of two governors and the current holder's signing capability."""
from copy import deepcopy
from unittest import TestCase

from cryptogenesis import (atomic_continuity as ac, chartered_test as ct, founder_authority as fa,
                           founder_continuity as fc, ledger, panel_recovery_test as panel, wallet)
from tests import test_chartered_test as charter


class PanelTrial(TestCase):
    @classmethod
    def setUpClass(cls):
        class Trial(charter.CharterTrial):
            pass
        cls.trial = Trial
        Trial.setUpClass()
        f, g = Trial.fixture.source, Trial.fixture.genesis
        plan = dict(review=Trial.policy, order=list(f.governors), terms=f.evidence, alternates=[])
        for name in (*panel.BODIES, "reserve"):
            plan[name] = {}
            for i in range(1 if name == "reserve" else 4):
                who = name + str(i)
                f.keys[who] = wallet.new_keys(f.crypto, ledger.PQ_ONLY_ALGORITHMS)
                plan[name][who] = ledger.make_policy(f.keys[who].values())
        g[ct.FIELD].update(panel_recovery=plan, enforce_coverage=True)
        g[fa.FIELD][ac.BOOK] = Trial.fixture.make_book(ac.origin(g), "a", f.founder, 1, opening=True)

    def setUp(self):
        self.t = self.trial()
        self.t.setUp()
        self.f = self.t.f
        self.key = self.t.office.find(self.f.founder)

    def act(self, decision, **changes):
        f = self.f
        p = dict(decision=decision, parent=f.chain.tip, event="credential-loss", designation=self.key,
                 evidence=f.evidence)
        if decision in (panel.HOLD, panel.NOTICE, panel.INSTALL):
            p.update(losses={"governor-0": "death", "governor-1": "irrevocable-resignation"},
                     eligibility="uncontested", alternates_exhausted=True)
        if decision in (panel.NOTICE, panel.INSTALL):
            case = self.t.current()["dispute"]
            p.update(case=case["case"], appointment=["governor-0", "reserve0"], notification=f.evidence)
        if decision == panel.INSTALL:
            p.update(notice=case["notice"], uncontested=True, rights=f.evidence, custody=f.evidence)
        p.update(changes)
        body = f.chain.transaction(fa.KIND, f.founder, p, valid_for=1)

        def sign(name, purpose):
            return f.sign(name, panel.message(body, purpose))

        if decision == panel.ENROLL:
            proof = dict(reserve_assent=sign(f.founder, "restore"),
                         reviewers={n: sign(n, "reviewers") for n in self.t.reviewers[:3]})
            return ledger.envelope(body, sign(f.founder, "pause"), proof,
                                   f.approvals(panel.message(body, "governors")))
        if decision == panel.CANCEL:
            return ledger.envelope(body, sign(f.founder, "cancel"))
        proof = sign("reserve0", "possession") if decision == panel.INSTALL else {}
        votes = {role: {role+str(i): sign(role+str(i), role) for i in range(3)} for role in panel.BODIES}
        return ledger.envelope(body, sign("arw", "event"), proof, votes)

    def test_minimum_restoration_then_separate_resolution_and_rekey(self):
        t, f = self.t, self.f
        t.seal(self.act(panel.ENROLL))
        self.assertIsNone(t.current()["dispute"])
        hold = self.act(panel.HOLD)
        for role in panel.BODIES:
            bad = deepcopy(hold)
            bad["approvals"][role].popitem()
            t.reject(bad, "panel quorum")
        t.reject(self.act(panel.HOLD, losses={"governor-0": "silence", "governor-1": "death"}), "permanent")
        t.reject(self.act(panel.HOLD, alternates_exhausted=False), "permanent")
        block = t.seal(hold, commit=False)
        weak = deepcopy(block)
        weak["certificate"].popitem()
        with self.assertRaises(ledger.LedgerError):
            f.chain.commit(weak)
        self.assertIsNone(t.current()["dispute"])
        f.chain.commit(block)
        f.blocks.append(block)
        case = t.current()["dispute"]
        self.assertEqual(case["start"], 2)
        self.assertEqual(f.chain.state["governors"], f.genesis["governors"])
        self.assertEqual(f.chain.state[fa.FIELD]["generation"], 1)
        t.reject(self.act(panel.NOTICE, appointment=["governor-1", "reserve0"]), "first vacant")
        t.seal(self.act(panel.NOTICE))
        t.reject(self.act(panel.INSTALL), "full review")
        while f.chain.height < 41:
            t.seal(t.payment())
        t.now = t.current()["dispute"]["earliest"]
        t.reject(self.act(panel.INSTALL, uncontested=False), "uncontested")
        bad = self.act(panel.INSTALL)
        bad["proof"] = {}
        t.reject(bad, "signature|possession")
        resolve = lambda: f.continuity_decision(fc.RESOLVE, self.key, "arl",
                                                 case=case["case"], upheld=[self.key])
        t.reject(resolve(), "vacant governor")
        t.seal(self.act(panel.INSTALL))
        self.assertEqual(t.current()["dispute"]["case"], case["case"])
        self.assertEqual(t.current()["dispute"]["start"], 2)
        self.assertEqual(set(f.chain.state["governors"]), {"reserve0", *f.governors[1:]})
        self.assertEqual(f.chain.state["retired_governors"], ["governor-0"])
        self.assertEqual(t.current()["vacancies"], ["governor-1"])
        with self.assertRaisesRegex(ledger.LedgerError, "vacant governor"):
            f.chain._governance_policy(f.chain.state, "rotate_governor",
                                       dict(governor="governor-1", policy={}))
        self.assertEqual(f.chain.state[fa.FIELD]["generation"], 1)
        f.approvals = lambda m: {n: f.sign(n, m) for n in ("reserve0", "governor-2", "governor-3")}
        t.seal(resolve())
        t.reject(f.activate_designation(self.key, "arl", "ar", event="credential-loss"), "signature")
        t.seal(f.activate_designation(self.key, "arw", "ar", event="credential-loss"))
        self.assertEqual(f.chain.state[fa.FIELD]["generation"], 2)
        self.assertEqual(f.chain.state[fa.FIELD]["identity"], f.founder)
        self.assertTrue(t.current()["coverage_gap"])
        t.office.replay()

    def test_advance_assent_is_separate_and_revocable(self):
        t = self.t
        bad = self.act(panel.ENROLL)
        bad["proof"]["reserve_assent"] = bad["signatures"]
        t.reject(bad, "signature")
        t.seal(self.act(panel.ENROLL))
        t.reject(self.act(panel.CANCEL, designation=self.f.evidence), "revocation")
        t.seal(self.act(panel.CANCEL))
        t.reject(self.act(panel.HOLD), "unrevoked")
