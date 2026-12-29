"""Pure state transition checks. No credentials, field findings or role admissions."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest

from . import mandate as m


def pin(name):
    return sha256(name.encode("ascii")).hexdigest()


def start(**kw):
    defaults = dict(network="test-fixture", build=pin("build"), authority=pin("instrument"),
                    opening=4, reviewers=["r"])
    return m.initial(m.instrument(**{**defaults, **kw}))


def nomination(state, seat, available=()):
    return m.action(state, "appoint", seat=seat, terms=pin("terms/" + seat),
                    control=pin("control/" + seat), available=list(available))


def add(state, seat, height, ready=()):
    return m.apply(state, nomination(state, seat, ready), height=height, founder=True,
                   consents=[seat], reviewers=["r"], seats=ready)


def four():
    state = start()
    for i in range(4):
        state = add(state, "g" + str(i), i + 1)
    return state


class Mandate(unittest.TestCase):
    def test_wrong_review_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            wrong = Path(tmp) / "review.zip"
            wrong.write_bytes(b"unrelated edition")
            with self.assertRaises(ValueError):
                m.verify_edition(wrong)

    def test_no_seats_no_votes_no_obligation(self):
        state = start(reviewers=[])
        decision = m.action(state, "record", subject=pin("topic"))
        prior = deepcopy(state)
        updated = m.apply(state, decision, height=1, founder=True)
        self.assertEqual(state, prior)
        self.assertEqual(updated["mode"], "founding")
        self.assertEqual(updated["roster"], {})
        self.assertEqual(updated["last"]["capacity"], "founding")
        self.assertEqual(updated["last"]["governor_votes"], 0)
        with self.assertRaises(ValueError):
            m.apply(updated, decision, height=2, founder=True)
        with self.assertRaises(ValueError):
            m.apply(state, m.action(state, "authorize", subject=pin("report")),
                    height=1, founder=True)

    def test_instrument_is_exact_and_nonfinancial(self):
        cfg = start()["instrument"]
        for extra in ({"edition": pin("other")}, {"schema": "v0"},
                      {"budget_atoms": 1}, {"budget_atoms": False}, {"scope": ["adopt"]},
                      {"through": -1}, {"opening": 0}, {"opening": True}, {"extra": True},
                      {"reviewers": ["r", "r"]}, {"reviewers": ["founder"]}):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                m.initial({**cfg, **extra})

    def test_one_origin_one_authority(self):
        decision = m.action(start(), "record", subject=pin("topic"))
        for state in (start(network="different"), start(build=pin("other")),
                      start(authority=pin("other")), start(opening=3)):
            with self.assertRaises(ValueError):
                m.apply(state, decision, height=1, founder=True)

    def test_scope_and_capacity(self):
        state = start()
        act = m.action(state, "authorize", subject=pin("report"))
        for change in ({"kind": "adopt"}, {"kind": "recover"}, {"kind": "transfer"},
                       {"amount": 0}, {"kind": "permit"}, {"subject": "0" * 64},
                       {"epoch": False}, {"predecessor": pin("unknown")}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                m.apply(state, {**act, **change}, height=1, founder=True, reviewers=["r"])
        for f, r, v in ((False, ["r"], []), (1, ["r"], []), (True, [], []),
                        (True, ["r"], ["g"]), (True, ["r", "r"], [])):
            with self.assertRaises(ValueError):
                m.apply(state, act, height=1, founder=f, reviewers=r, seats=v)

    def test_verified_acceptance_no_mutation(self):
        state = start()
        original = deepcopy(state)
        act = nomination(state, "g")
        for f, r, c in ((False, ["r"], ["g"]), (True, [], ["g"]), (True, ["r"], []),
                        (True, ["r"], ["another"]), (True, ["g"], ["g"])):
            with self.assertRaises(ValueError):
                m.apply(state, act, height=1, founder=f, reviewers=r, consents=c)
        self.assertEqual(state, original)
        with self.assertRaises(ValueError):
            add(state, "r", 1)
        one = add(state, "g", 1)
        with self.assertRaises(ValueError):
            add(one, "g", 2)
        other = nomination(one, "other")
        with self.assertRaises(ValueError):
            m.apply(one, {**other, "control": act["control"]}, height=2,
                    founder=True, reviewers=["r"], consents=["other"])

    def test_partial_roster_is_not_an_ordinary_body(self):
        state = add(start(), "g", 1)
        act = m.action(state, "authorize", subject=pin("report"))
        successor = m.apply(state, act, height=2, founder=True, reviewers=["r"])
        self.assertEqual(successor["last"]["governor_votes"], 0)
        with self.assertRaises(ValueError):
            m.apply(state, m.action(state, "ready"), height=2, founder=False,
                    seats=["g"], reviewers=["r"])

    def test_reviewer_denominator(self):
        state = start(reviewers=["r0", "r1", "r2", "r3"])
        act = m.action(state, "authorize", subject=pin("report"))
        with self.assertRaises(ValueError):
            m.apply(state, act, height=1, founder=True, reviewers=["r0", "r1"])
        m.apply(state, act, height=1, founder=True, reviewers=["r0", "r1", "r3"])

    def test_activation_with_last_appointment(self):
        state = start(opening=1)
        activated = add(state, "g", 1, ["g"])
        self.assertEqual(activated["mode"], "ordinary")
        self.assertEqual(activated["retired_at"], 1)
        self.assertEqual(activated["last"]["governor_votes"], 0)
        with self.assertRaises(ValueError):
            m.apply(state, nomination(state, "g", ["g"]), height=1, founder=True,
                    consents=["g"], reviewers=["r"])

    def test_atomic_irreversible_transition_and_fresh_proceedings(self):
        state = four()
        self.assertEqual(state["mode"], "founding")
        act = m.action(state, "ready")
        pending = m.action(state, "record", subject=pin("proposal"))
        for voters in ([], ["g0", "g1"], ["g0", "g0", "g1"], ["g0", "g1", "wrong"]):
            with self.assertRaises(ValueError):
                m.apply(state, act, height=5, founder=False, seats=voters, reviewers=["r"])
        votes = ["g0", "g1", "g3"]
        ordinary = m.apply(state, act, height=5, founder=False, seats=votes, reviewers=["r"])
        self.assertEqual(ordinary["mode"], "ordinary")
        self.assertEqual(ordinary["retired_at"], 5)
        self.assertEqual(ordinary["last"]["ready_seats"], votes)
        for proposal in (pending, m.action(ordinary, "record", subject=pin("proposal")),
                         m.action(ordinary, "terminate")):
            with self.assertRaises(ValueError):
                m.apply(ordinary, proposal, height=6, founder=True)
        report = m.action(ordinary, "authorize", subject=pin("report"))
        with self.assertRaises(ValueError):
            m.apply(ordinary, report, height=6, founder=False, seats=votes[:2], reviewers=["r"])
        accepted = m.apply(ordinary, report, height=6, founder=False, seats=votes, reviewers=["r"])
        self.assertEqual(accepted["last"]["governor_votes"], 3)
        # Pure additions are prospective. Three seats no longer suffice for five.
        five = add(ordinary, "g4", 6)
        self.assertEqual(five["mode"], "ordinary")
        self.assertEqual(five["retired_at"], 5)
        with self.assertRaises(ValueError):
            m.apply(five, report, height=7, founder=False, seats=votes + ["g4"], reviewers=["r"])
        fresh = m.action(five, "authorize", subject=pin("report"))
        with self.assertRaises(ValueError):
            m.apply(five, fresh, height=7, founder=False, seats=votes, reviewers=["r"])
        m.apply(five, fresh, height=7, founder=False, seats=votes + ["g4"], reviewers=["r"])

    def test_early_end_and_expiry(self):
        state = start(opening=1, through=1)
        self.assertEqual(m.mode_at(state, 1), "founding")
        self.assertEqual(m.mode_at(state, 2), "held")
        held = m.apply(state, m.action(state, "terminate"), height=1, founder=True)
        self.assertEqual(held["mode"], "held")
        for prior in (state, held):
            with self.assertRaises(ValueError):
                m.apply(prior, m.action(prior, "record", subject=pin("report")),
                        height=2, founder=True)
            ordinary = add(prior, "g", 3, ["g"])
            self.assertEqual(ordinary["mode"], "ordinary")
            self.assertEqual(ordinary["retired_at"], 2 if prior is state else 1)


if __name__ == "__main__":
    unittest.main()
