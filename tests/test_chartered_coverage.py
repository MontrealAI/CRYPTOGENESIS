"""D9 coverage on disposable, explicitly enrolled timed TEST histories."""
from unittest import TestCase

from cryptogenesis import (atomic_continuity as ac, chartered_test as ct, founder_authority as fa,
                           founder_continuity as fc, ledger)
from tests import test_chartered_test as charter


class EffectiveCoverage(TestCase):
    @classmethod
    def setUpClass(cls):
        class Trial(charter.CharterTrial):
            pass

        cls.fixture = Trial
        Trial.setUpClass()
        f, g = Trial.fixture.source, Trial.fixture.genesis
        g[ct.FIELD]["enforce_coverage"] = True
        g[fa.FIELD][ac.BOOK] = Trial.fixture.make_book(ac.origin(g), "a", f.founder, 1, opening=True)

    def setUp(self):
        self.t = self.fixture()
        self.t.setUp()
        self.f = self.t.f
        self.f.certify = self.t.seal

    def test_origin_needs_lawful_schedule_and_explicit_enrollment(self):
        g = self.f.genesis
        g[ct.FIELD]["enforce_coverage"] = 1
        with self.assertRaisesRegex(ledger.LedgerError, "unknown TEST coverage"):
            _ = self.f.chain
        g[ct.FIELD]["enforce_coverage"] = True
        g[ct.FIELD]["legal_expiry"] = self.t.now
        with self.assertRaisesRegex(ledger.LedgerError, "expired at origin"):
            _ = self.f.chain

    def test_deadline_holds_decisions_on_the_entering_block_but_preserves_payments(self):
        t, f = self.t, self.f
        t.seal(t.amendment("publish", t.terms(["reader-a"])))
        key, = t.current()["pending"]
        t.now = t.current()["pending"][key]["notice"]
        t.seal(t.amendment("ratify", key))
        ordinary = f.payment()
        t.seal(t.payment())
        t.now = f.genesis[ct.FIELD]["legal_expiry"]
        t.reject(t.amendment("activate", key), "restore continuity")
        t.seal(f.spending_envelope(ordinary))
        self.assertTrue(t.current()["coverage_gap"])
        self.assertEqual(f.reserve_mandate()["spent_atoms"], 109)
        self.assertEqual("invalidated", t.current()["last_disposition"]["status"])
        self.assertEqual(0, t.current()["revision"])
        t.seal(t.payment())
        f.decide("veto", f.payment())
        t.seal(f.control(dict(decision="suspend")))
        t.reject(f.control(dict(decision="resume")), "restore continuity")
        t.office.replay()

    def test_denied_alternate_requires_replacement_before_discretionary_execution(self):
        t, f = self.t, self.f
        action = f.chain.transaction("rotate_governor", "governance", {
            "governor": f.governors[0],
            "policy": ledger.make_policy(f.keys["rotated-founder"].values(), version=2),
        })
        f.decide("authorize", action)
        rotation = ledger.envelope(action, proof=f.sign("rotated-founder", ledger.proof_message(action)),
                                   approvals=f.approvals(ledger.tx_message(action)))
        primary, alternate = t.office.find("ap"), t.office.find("aa")
        t.seal(f.continuity_decision(fc.HOLD, primary, "apw", case=None, event="death"))
        case = t.current()["dispute"]["case"]
        t.seal(f.continuity_decision(fc.RESOLVE, alternate, "aaw", case=case, upheld=[primary]))
        self.assertTrue(t.current()["coverage_gap"])
        t.reject(rotation, "restore continuity")
        t.reject(f.control(dict(decision="authorize", action=f.payment(), evidence=f.evidence,
                                through_height=10)), "restore continuity")
        t.seal(f.control(dict(decision=fc.REVOKE, parent=f.chain.tip, designation=alternate)))
        t.seal(t.payment())
        f.new_designation(f.successor, "contingency-witness", "succession",
                          sorted(fc.EVENTS["succession"]), priority=1, post_window_witness="after-window-witness")
        self.assertFalse(t.current()["coverage_gap"])
        t.seal(rotation)
        t.office.replay()

    def test_rotation_cannot_reset_an_unchanged_designation(self):
        t, f = self.t, self.f
        primary, alternate = t.office.find("ap"), t.office.find("aa")
        t.seal(f.continuity_decision(fc.HOLD, primary, "apw", case=None, event="death"))
        case = t.current()["dispute"]["case"]
        t.seal(f.continuity_decision(fc.RESOLVE, alternate, "aaw", case=case, upheld=[primary]))
        rotation = dict(decision="rotate", identity=f.founder, evidence=f.evidence,
                        policy=dict(f.policies["rotated-founder"], version=2))
        t.seal(f.control(rotation, proof_by="rotated-founder"))
        self.assertTrue(t.current()["coverage_gap"])
        t.reject(f.continuity_decision(fc.HOLD, alternate, "aaw", case=None, event="death"),
                 "cannot restart")
        t.reject(t.office.transfer("aa", "death", "h"), "opportunity closed")
        t.seal(t.office.transfer("ap", "death", "b"))
        self.assertFalse(t.current()["coverage_gap"])
        self.assertEqual(t.current()["windows"], {})
        t.office.replay()
