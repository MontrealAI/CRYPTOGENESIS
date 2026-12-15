"""Event-isolated, disposable court tests. No production authority."""
from copy import deepcopy
from unittest import TestCase

from cryptogenesis import atomic_continuity as ac, chartered_test as ct, founder_authority as fa
from cryptogenesis import founder_continuity as fc, ledger, panel_recovery_test as panel
from tests import test_chartered_hearings as hearings, test_chartered_recovery as renewals

DEATH, LOSS = "death", "credential-loss"


class SeparateEvents(TestCase):
    @classmethod
    def setUpClass(cls):
        class Fixture(hearings.DisputeReview):
            pass
        cls.fixture = Fixture
        Fixture.setUpClass()
        office = Fixture.fixture.trial.fixture
        f, g = office.source, office.genesis
        g[ct.FIELD]["event_cases"] = True
        book = g[fa.FIELD][ac.BOOK]
        root = ac.challenge(ac.origin(g), book["plans"])
        for i, key in enumerate(("ap", "aa", "ar", "as")):
            m = ac.message(root, "accept", i)
            book["acceptances"][i] = dict(recipient=f.sign(key, m), witness=f.sign(key+"w", m),
                                          post_window_witness=f.sign(key+"l", m))
        book.update(holder=f.sign(f.founder, ac.message(root, "holder")),
                    governors=f.approvals(ac.message(root, "governors")))

    def setUp(self):
        self.h = self.fixture()
        self.h.setUp()
        self.t, self.f = self.h.t, self.h.f
        self.ids = {DEATH: self.t.office.find("ap"), LOSS: self.h.trial.key}
        self.original = self.f.chain.chain_id

    def hold(self, event):
        return self.f.continuity_decision(fc.HOLD, self.ids[event],
                                          "arw" if event == LOSS else "apw", case=None, event=event)

    def pending(self, event):
        return self.t.current()["dispute"][event]

    def review(self, event, phase, upheld=None, role=None):
        f = self.f
        role = role or ("appeal" if phase == "appeal" else "hearing")
        p = dict(decision=panel.REVIEW, parent=f.chain.tip, phase=phase,
                 case=self.pending(event)["case"], evidence=f.evidence)
        if upheld is not None:
            p.update(upheld=upheld, hearing_record=f.evidence)
        body = f.chain.transaction(fa.KIND, f.founder, p, valid_for=1)
        votes = {role + str(i): f.sign(role + str(i), panel.message(body, role)) for i in range(3)}
        return ledger.envelope(body, approvals=votes)

    def decision(self, event, upheld, receipt=None):
        case = self.pending(event)
        key, who = (self.ids[LOSS], "arl") if event != DEATH else (self.t.office.find("aa"), "aaw")
        return self.f.continuity_decision(fc.RESOLVE, key, who, case=case["case"], upheld=upheld,
                                          evidence=receipt or case["review"]["final"]["receipt"])

    def judge(self, event, upheld):
        t = self.t
        t.seal(self.review(event, "assign"))
        t.seal(self.review(event, "ruling", upheld))
        t.reject(self.review(event, "appeal", upheld, role="hearing"), "quorum")
        t.seal(self.review(event, "appeal", upheld))

    def restart(self):
        self.f.chain = self.t.office.replay()
        self.assertEqual(self.f.chain.chain_id, self.original)
        self.assertEqual(sum(x["balance"] for x in self.f.chain.state["accounts"].values()), 10**18)

    def test_last_height_and_denied_succession_cannot_count_as_coverage(self):
        t, f = self.t, self.f
        t.seal(self.hold(DEATH))
        first = deepcopy(self.pending(DEATH))
        t.reject(self.hold(DEATH), "distinct exact event")
        weak = self.hold(LOSS)
        weak["approvals"].popitem()
        t.reject(weak, "governor")
        t.seal(self.hold(LOSS))
        self.assertEqual(first, self.pending(DEATH))
        second = deepcopy(self.pending(LOSS))
        self.assertEqual(second["start"], second["eligible"][self.ids[LOSS]])
        self.assertNotEqual(first["case"], second["case"])
        self.restart()
        t.seal(t.payment())
        t.reject(self.review(LOSS, "ruling", []), "stage")
        self.judge(DEATH, [])
        self.assertEqual(second, self.pending(LOSS))
        self.judge(LOSS, [self.ids[LOSS]])
        t.reject(self.decision(LOSS, [self.ids[LOSS]], self.pending(DEATH)["review"]["final"]["receipt"]),
                 "appellate")
        t.seal(self.decision(DEATH, []))
        t.reject(t.office.transfer("ap", DEATH, "b"), "certified resolution")
        self.restart()
        t.seal(self.decision(LOSS, [self.ids[LOSS]]))
        self.assertIsNone(t.current()["dispute"])
        self.assertEqual(f.founder, f.chain.state[fa.FIELD]["identity"])
        t.reject(t.office.transfer("ap", DEATH, "b"), "opportunity closed")
        renewal = renewals.RecoveryRenewal()
        renewal.trial, renewal.f = t, f
        t.seal(t.payment())
        t.now += 10
        # No death designations survived. An upheld credential decision
        # cannot recreate them or supply complete succession coverage.
        t.reject(renewal.recover(), "complete next-height coverage")
        self.restart()
        office = f.chain.state[fa.FIELD]
        self.assertEqual((office["identity"], office["generation"]), (f.founder, 1))
        self.assertTrue(t.current()["coverage_gap"])

    def test_reverse_order_clock_closes_without_activation(self):
        t = self.t
        t.seal(self.hold(LOSS))
        t.seal(self.hold(DEATH))
        self.judge(LOSS, [self.ids[LOSS]])
        t.seal(self.decision(LOSS, [self.ids[LOSS]]))
        key = self.ids[LOSS] + "/" + LOSS
        ruling = self.f.chain.height
        t.now += 10
        t.seal(t.payment())
        self.assertIsNone(t.current()["windows"][key]["closed"])
        t.seal(t.payment())
        self.assertEqual(t.current()["windows"][key]["closed"], ruling + 2)
        self.judge(DEATH, [self.ids[DEATH]])
        t.seal(self.decision(DEATH, [self.ids[DEATH]]))
        self.restart()
        self.assertEqual(set(t.current()["conflicting_dispositions"]), {DEATH, LOSS})
        t.reject(t.office.transfer("ap", DEATH, "b"), "independent reconciliation")
        t.reject(self.f.activate_designation(self.ids[LOSS], "arw", "ar", event=LOSS),
                 "independent reconciliation")
        t.seal(t.payment())
        self.assertEqual(t.current()["windows"][key]["closed"], ruling + 2)

    def test_only_undisputed_successor_can_take_office(self):
        t, f = self.t, self.f
        t.seal(self.hold(LOSS))
        t.seal(self.hold(DEATH))
        self.judge(LOSS, [])
        self.judge(DEATH, [self.ids[DEATH]])
        t.seal(self.decision(LOSS, []))
        t.reject(t.office.transfer("ap", DEATH, "b"), "certified resolution")
        t.seal(self.decision(DEATH, [self.ids[DEATH]]))
        self.assertEqual(f.chain.state[fa.FIELD]["identity"], f.founder)
        pending = t.office.transfer("ap", DEATH, "b")
        block = t.seal(pending, commit=False)
        self.restart()
        f.chain.commit(block)
        f.blocks.append(block)
        t.reject(pending, "stale")
        self.restart()
        office = f.chain.state[fa.FIELD]
        self.assertEqual((office["identity"], office["generation"]), ("ap", 2))
        self.assertFalse(t.current()["coverage_gap"])

    def test_recovery_renews_after_distinct_compromise_denied(self):
        t, f = self.t, self.f
        other = "credential-compromise"
        self.ids[other] = self.ids[LOSS]
        t.seal(f.continuity_decision(fc.HOLD, self.ids[LOSS], "arw", case=None, event=other))
        t.seal(self.hold(LOSS))
        self.judge(other, [])
        self.judge(LOSS, [self.ids[LOSS]])
        t.seal(self.decision(other, []))
        t.seal(self.decision(LOSS, [self.ids[LOSS]]))
        r = renewals.RecoveryRenewal()
        r.trial, r.f = t, f
        t.seal(t.payment())
        t.now += 10
        t.seal(r.recover())
        self.restart()
        office = f.chain.state[fa.FIELD]
        self.assertEqual((office["identity"], office["generation"]), (f.founder, 2))
        self.assertFalse(t.current()["coverage_gap"])

    def test_standing_pause_preserves_vacancies(self):
        t, act = self.t, self.h.trial.act
        t.seal(act(panel.ENROLL))
        t.seal(act(panel.HOLD))
        self.assertEqual(t.current()["vacancies"], ["governor-0", "governor-1"])
        t.reject(self.hold(DEATH), "vacant governor")
        self.restart()

    def test_missing_witness_and_revocation_cannot_preserve_dead_route(self):
        t, f = self.t, self.f
        hold = self.hold(DEATH)
        hold["signatures"] = {}
        t.reject(hold, "signature")
        t.seal(f.control(dict(decision=fc.REVOKE, parent=f.chain.tip, designation=self.ids[DEATH])))
        t.reject(self.hold(DEATH), "no matching certified continuity designation")
        t.seal(self.hold(LOSS))
        t.reject(self.hold(LOSS), "outside their certified window")
        self.restart()
        self.assertEqual(set(t.current()["dispute"]), {LOSS})

    def test_stale_generation_and_late_witness_cannot_activate(self):
        t, f = self.t, self.f
        original = self.hold(DEATH)
        t.seal(self.hold(LOSS))
        self.judge(LOSS, [self.ids[LOSS]])
        t.seal(self.decision(LOSS, [self.ids[LOSS]]))
        renewal = renewals.RecoveryRenewal()
        renewal.trial, renewal.f = t, f
        t.reject(renewal.recover(witness="arl"), "signature")
        t.seal(renewal.recover())
        t.reject(original, "stale founder")
        t.seal(self.hold(DEATH))
        self.assertEqual(self.pending(DEATH)["generation"], 2)
        self.restart()

    def test_panel_quorum_restores_only_enrolled_seat(self):
        t, f, act = self.t, self.f, self.h.trial.act
        t.seal(act(panel.ENROLL))
        t.seal(act(panel.HOLD))
        # Existing PanelTrial constructs a message from the case readback.
        # The new map exposes that exact record under its event.
        from unittest.mock import patch
        def scoped(decision):
            public_view = deepcopy(t.current())
            public_view["dispute"] = public_view["dispute"][LOSS]
            with patch.object(t, "current", return_value=public_view):
                return act(decision)
        t.seal(scoped(panel.NOTICE))
        t.now = self.pending(LOSS)["earliest"]
        t.seal(self.review(LOSS, "appeal", [self.ids[LOSS]]))
        self.restart()
        before = deepcopy(self.pending(LOSS))
        t.seal(scoped(panel.INSTALL))
        self.assertEqual(self.pending(LOSS), before)
        self.assertEqual(t.current()["vacancies"], ["governor-1"])
        t.reject(self.decision(LOSS, [self.ids[LOSS]]), "vacant governor")
        f.approvals = lambda m: {n: f.sign(n, m) for n in ("reserve0", "governor-2", "governor-3")}
        t.seal(self.decision(LOSS, [self.ids[LOSS]]))
        self.assertEqual(f.chain.state[fa.FIELD]["generation"], 1)
        self.restart()
