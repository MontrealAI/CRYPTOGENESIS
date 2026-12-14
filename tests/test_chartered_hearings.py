"""Valueless TEST only. Roles use distinct disposable keys under one test operator."""
from copy import deepcopy
from unittest import TestCase

from cryptogenesis import (atomic_continuity as ac, chartered_procedure as cp, chartered_test as ct,
                           founder_authority as fa, founder_continuity as fc, ledger,
                           panel_recovery_test as panel, wallet)
from tests import test_chartered_panels as panels, test_chartered_recovery as renewals


class DisputeReview(TestCase):
    @classmethod
    def setUpClass(cls):
        class Trial(panels.PanelTrial):
            pass
        cls.fixture = Trial
        Trial.setUpClass()
        office = Trial.trial.fixture
        f, g = office.source, office.genesis
        courts = dict(rules=f.evidence)
        for role in panel.COURTS:
            courts[role] = {}
            for i in range(4):
                name = role + str(i)
                f.keys[name] = wallet.new_keys(f.crypto, ledger.PQ_ONLY_ALGORITHMS)
                courts[role][name] = ledger.make_policy(f.keys[name].values())
        g[ct.FIELD]["panel_recovery"]["adjudication"] = courts
        g[ct.FIELD]["profile"] = ct.EXTENDED
        g[fa.FIELD][fc.CHARTER] = cp.CHARTER
        g[ct.FIELD][cp.FIELD] = dict(operators=["operator-a", "operator-b"], owners=["founder"])
        for name in g[ct.FIELD][cp.FIELD]["operators"]:
            f.keys[name] = wallet.new_keys(f.crypto, ledger.PQ_ONLY_ALGORITHMS)
            g["accounts"][name] = dict(balance=0, policy=ledger.make_policy(f.keys[name].values()))
        # The pause must be certified on the final actionable height of the
        # recovery route. All other protections still cover the renewal.
        book = g[fa.FIELD][ac.BOOK]
        book["plans"][2]["through_height"] = 2
        root = ac.challenge(ac.origin(g), book["plans"])
        for i, key in enumerate(("ap", "aa", "ar", "as")):
            m = ac.message(root, "accept", i)
            book["acceptances"][i] = dict(recipient=f.sign(key, m), witness=f.sign(key + "w", m),
                                          post_window_witness=f.sign(key + "l", m))
        book.update(holder=f.sign(f.founder, ac.message(root, "holder")),
                    governors=f.approvals(ac.message(root, "governors")))

    def setUp(self):
        self.trial = self.fixture()
        self.trial.setUp()
        self.t, self.f = self.trial.t, self.trial.f
        self.assertEqual(self.t.current()["instrument"], cp.CONSTITUTION)
        self.assertEqual(self.t.current()[fc.CHARTER], cp.CHARTER)

    def review(self, phase, upheld=None, *, role=None):
        f = self.f
        role = role or ("appeal" if phase == "appeal" else "hearing")
        p = dict(decision=panel.REVIEW, parent=f.chain.tip, phase=phase,
                 case=self.t.current()["dispute"]["case"], evidence=f.evidence)
        if upheld is not None:
            p.update(upheld=upheld, hearing_record=f.evidence)
        body = f.chain.transaction(fa.KIND, f.founder, p, valid_for=1)
        votes = {role + str(i): f.sign(role + str(i), panel.message(body, role)) for i in range(3)}
        return ledger.envelope(body, approvals=votes)

    def resolve(self, key, witness, upheld, *, evidence=None):
        case = self.t.current()["dispute"]
        receipt = (case["review"]["final"] or {}).get("receipt", self.f.evidence)
        return self.f.continuity_decision(fc.RESOLVE, key, witness, case=case["case"],
                                          upheld=upheld, evidence=evidence or receipt)

    def test_separate_hearing_and_appeal_change_eligible_successor(self):
        t, f = self.t, self.f
        primary, alternate = t.office.find("ap"), t.office.find("aa")
        t.seal(f.continuity_decision(fc.HOLD, primary, "apw", case=None, event="death"))
        t.reject(self.resolve(alternate, "aaw", [primary]), "appellate")
        t.reject(self.review("ruling", [primary]), "stage")
        t.reject(self.review("assign", role="confirmation"), "quorum")
        t.seal(self.review("assign"))
        t.now += 6 * ct.DAY
        t.seal(self.review("status"))
        t.now += 4 * ct.DAY
        t.reject(self.review("ruling", [self.trial.key]), "timely")
        t.seal(self.review("ruling", [primary]))
        t.reject(self.resolve(alternate, "aaw", [primary]), "appellate")
        t.reject(self.review("appeal", [alternate], role="hearing"), "quorum")
        t.seal(self.review("appeal", [alternate]))
        t.reject(self.review("appeal", [primary]), "stage")
        t.reject(self.resolve(alternate, "aaw", [primary]), "appellate")
        t.reject(self.resolve(alternate, "aaw", [alternate], evidence=f.evidence), "appellate")
        t.reject(self.resolve(primary, "apw", [alternate]), "separate enrolled")
        t.seal(self.resolve(alternate, "aaw", [alternate]))
        t.reject(t.office.transfer("ap", "death", "b"), "opportunity closed")
        t.seal(t.office.transfer("aa", "death", "b"))
        self.assertEqual(f.chain.state[fa.FIELD]["identity"], "aa")
        t.office.replay()

    def test_concurrent_loss_escalates_without_appointing_or_manufacturing_finality(self):
        t, f, key = self.t, self.f, self.trial.key
        act = self.trial.act
        t.seal(act(panel.ENROLL))
        t.seal(act(panel.HOLD))
        t.seal(act(panel.NOTICE))
        t.now += 7 * ct.DAY
        t.reject(self.review("assign"), "uncertain dispute deadline")
        t.reject(self.review("appeal", [key]), "uncertain dispute deadline")
        t.now = t.current()["dispute"]["earliest"]
        t.seal(t.payment())
        t.reject(self.review("assign"), "escalation")
        judgment = self.review("appeal", [key])
        weak = deepcopy(judgment)
        weak["approvals"].popitem()
        t.reject(weak, "panel quorum")
        block = t.seal(judgment, commit=False)
        weak = deepcopy(block)
        weak["certificate"].popitem()
        with self.assertRaises(ledger.LedgerError):
            f.chain.commit(weak)
        f.chain = t.office.replay()
        self.assertIsNone(t.current()["dispute"]["review"]["final"])
        f.chain.commit(block)
        f.blocks.append(block)
        final = t.current()["dispute"]["review"]["final"]
        self.assertTrue(final["escalated"])
        self.assertEqual(f.chain.state["governors"], f.genesis["governors"])
        t.seal(act(panel.INSTALL))
        self.assertEqual(t.current()["dispute"]["review"]["final"], final)
        t.reject(self.resolve(key, "arl", [key]), "vacant governor")
        f.approvals = lambda m: {n: f.sign(n, m) for n in ("reserve0", "governor-2", "governor-3")}
        t.seal(self.resolve(key, "arl", [key]))
        t.reject(f.activate_designation(key, "arl", "ar", event="credential-loss"), "signature")
        renewal = renewals.RecoveryRenewal()
        renewal.trial, renewal.f = t, f
        t.reject(renewal.recover(omit="post_window_witness"), "signature|possession")
        t.seal(t.payment())
        t.now += 10
        t.seal(renewal.recover())
        self.assertFalse(t.current()["coverage_gap"])
        self.assertEqual(f.chain.state[fa.FIELD]["generation"], 2)
        self.assertEqual(f.chain.state[fa.FIELD]["identity"], f.founder)
        t.reject(f.control(dict(decision="resume")), "signature")
        t.seal(f.control(dict(decision="resume"), signed_by="ar"))
        t.office.replay()

    def test_weekly_reports_cannot_extend_the_30_day_decision_deadline(self):
        t, f = self.t, self.f
        primary, alternate = t.office.find("ap"), t.office.find("aa")
        t.seal(f.continuity_decision(fc.HOLD, primary, "apw", case=None, event="death"))
        t.seal(self.review("assign"))
        for day in (6, 12, 18, 24, 29):
            t.now = t.anchor + day * ct.DAY
            t.seal(self.review("status"))
        t.now = t.anchor + 31 * ct.DAY
        t.reject(self.review("ruling", [primary]), "escalation")
        t.reject(self.review("status"), "escalation")
        t.reject(self.resolve(alternate, "aaw", [primary]), "appellate")
        t.seal(self.review("appeal", []))
        t.reject(t.office.transfer("ap", "death", "d"), "separate certified resolution")
        t.seal(self.resolve(alternate, "aaw", []))
        t.reject(t.office.transfer("ap", "death", "d"), "opportunity closed")
        t.reject(t.office.transfer("aa", "death", "d"), "opportunity closed")
        t.office.replay()

    def test_enrolled_hearing_and_appeal_roles_cannot_overlap(self):
        f = self.f
        schedule = deepcopy(f.genesis[ct.FIELD]["panel_recovery"])
        courts = schedule["adjudication"]
        courts["appeal"]["appeal0"] = courts["hearing"]["hearing0"]
        with self.assertRaisesRegex(ledger.LedgerError, "key reuse"):
            panel.validate(f.chain, f.chain.state, schedule)
        courts["appeal"]["certification0"] = courts["appeal"].pop("appeal0")
        with self.assertRaisesRegex(ledger.LedgerError, "independent panel identities"):
            panel.validate(f.chain, f.chain.state, schedule)
