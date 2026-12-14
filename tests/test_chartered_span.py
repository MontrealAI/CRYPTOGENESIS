"""Local native TEST exercises only. No external assents or wall-clock proof."""
from copy import deepcopy
from itertools import combinations
from unittest import TestCase

from cryptogenesis import chartered_test as ct, codec, ledger
from tests import test_chartered_test as trials


def enroll(trial):
    from cryptogenesis import atomic_continuity as ac, founder_authority as fa
    g = trial.f.genesis
    g[ct.FIELD].update(profile=ct.EXTENDED, enforce_coverage=True)
    g[fa.FIELD][ac.BOOK] = trial.fixture.make_book(ac.origin(g), "a", trial.f.founder, 1, opening=True)


def span_rule(trial):
    # d AND (b OR unanimous governors). No reviewer-only threshold circuit
    # can distinguish two proposals with identical reviewer votes.
    _, b, _, d = trial.reviewers
    return {"schema": ct.SPAN, "target": 3, "rows": [
        {"reviewer": d, "mask": 1},
        {"reviewer": b, "mask": 2},
        {"unanimous": "governors", "mask": 2},
    ]}


def proposal_terms(trial, rule, delay=4):
    terms = trial.terms(rule, delay)
    current = trial.current()
    if isinstance(rule, dict) or isinstance(current["procedure"], dict):
        terms.update(ct.transition_pins(current, rule))
    return terms


def replace_seat(t):
    from cryptogenesis import atomic_continuity as ac, founder_authority as fa
    f = t.f
    outgoing, incoming = f.validators[-1], "rotated-founder"
    action = f.chain.transaction("replace_validator", "governance", dict(
        outgoing=outgoing, incoming=incoming, policy=f.policies[incoming], payee=f.payees[-1]))
    permit = dict(decision="authorize", action=action, evidence=f.evidence, through_height=f.chain.height + 2)
    t.reject(f.control(permit), "seat review")
    permit.update(parent=f.chain.tip, rights=f.evidence, custody=f.evidence)
    body = f.chain.transaction(fa.KIND, f.founder, permit, valid_for=1)
    votes = {n: f.sign(n, ac.amendment_message(body, "seat-review")) for n in t.reviewers[:3]}
    item = ledger.envelope(body, f.sign(f.founder, fa.message(body)), dict(policy=t.policy, reviewers=votes))
    short = deepcopy(item)
    short["proof"]["reviewers"].popitem()
    t.reject(short, "independent review quorum")
    t.seal(item)
    t.seal(ledger.envelope(action, proof=f.sign(incoming, ledger.proof_message(action)),
                           approvals=f.approvals(ledger.tx_message(action))))
    t.assertIn(outgoing, f.chain.state["retired_validators"])
    t.assertIn(incoming, f.chain.state["validators"])


class VotePrograms(TestCase):
    @classmethod
    def setUpClass(cls):
        class Trial(trials.CharterTrial):
            pass
        Trial.setUpClass()
        cls.trial = Trial

    def setUp(self):
        self.t = self.trial()
        self.t.setUp()
        enroll(self.t)

    def test_elimination_matches_exhaustive_subsets(self):
        for size in range(5):
            for rows in combinations(range(1, 9), size):
                outcomes = {0}
                for mask in rows:
                    outcomes |= {x ^ mask for x in outcomes}
                for target in range(1, 16):
                    self.assertEqual(ct._spans(rows, target), target in outcomes)

    def test_new_rule_cannot_admit_itself_or_ignore_the_migration(self):
        t = self.t
        rule = span_rule(t)
        terms = proposal_terms(t, rule)
        wrong = deepcopy(terms)
        wrong["procedure"]["target"] = 2
        t.reject(t.amendment("publish", wrong), "program or migration")
        t.reject(t.amendment("publish", dict(terms, migration=t.f.evidence)), "program or migration")
        for bad in (dict(rule, target=True), dict(rule, target=4), dict(rule, schema="unknown"),
                    dict(rule, rows=rule["rows"] * 17), dict(rule, rows=[dict(unanimous="founder", mask=3)]),
                    dict(rule, rows=[dict(reviewer="absent", mask=1)]),
                    dict(rule, rows=[dict(reviewer=r, mask=3) for r in t.reviewers])):
            with self.assertRaises(ledger.LedgerError):
                ct._admit(t.current(), proposal_terms(t, bad), t.reviewers)
        # The candidate would accept these voters, but the predecessor requires a.
        t.seal(t.amendment("publish", t.terms([t.reviewers[0]], delay=3)))
        key, = t.current()["pending"]
        t.now = t.current()["pending"][key]["notice"]
        t.seal(t.amendment("ratify", key))
        t.seal(t.amendment("activate", key))
        t.reject(t.amendment("publish", proposal_terms(t, rule), t.reviewers[1:]), "predecessor reviewer")

    def test_roster_change_preserves_notice_but_not_earlier_ratification(self):
        t = self.t
        terms = proposal_terms(t, span_rule(t), delay=6)
        t.seal(t.amendment("publish", terms))
        key, = t.current()["pending"]
        t.now = t.current()["pending"][key]["notice"]
        t.seal(t.amendment("ratify", key))
        t.reject(t.amendment("ratify", key), "duplicate")
        replace_seat(t)
        self.assertEqual(t.current()["pending"][key]["notice"], t.now)
        t.seal(t.payment())
        t.reject(t.amendment("activate", key), "same current ratification")
        self.assertEqual(t.current()["revision"], 0)

    def test_actual_governor_signatures_change_the_same_reviewers_result(self):
        from cryptogenesis import atomic_continuity as ac, founder_authority as fa
        t, f = self.t, self.t.f
        terms = proposal_terms(t, span_rule(t), delay=3)
        t.seal(t.amendment("publish", terms))
        key, = t.current()["pending"]
        t.now = t.current()["pending"][key]["notice"]
        evidence = f.evidence
        f.evidence = codec.digest("changed", evidence)
        t.reject(t.amendment("ratify", key), "fresh notice")
        f.evidence = evidence
        t.seal(t.amendment("ratify", key))
        t.seal(t.amendment("activate", key))
        a, _, c, d = t.reviewers
        tx = t.amendment("publish", proposal_terms(t, [c]), [a, c, d])
        t.reject(tx, "predecessor vote program")
        body = tx["body"]
        names = body["payload"]["signers"]
        names["governors"] = sorted(f.governors)
        message = fa.message(body)
        tx["approvals"] = {n: f.sign(n, message) for n in f.governors}
        tx["signatures"] = f.sign(f.founder, message)
        for role in ("participants", "reviewers"):
            tx["proof"][role] = {n: f.sign(n, ac.amendment_message(body, role)) for n in names[role]}
        t.seal(tx)
        self.assertEqual(len(t.current()["pending"]), 1)
        t.office.replay()

    def test_old_origin_rejects_extension_and_unknown_profile_stops(self):
        t = self.trial()
        t.setUp()
        self.assertNotIn("profile", t.current())
        t.reject(t.amendment("publish", proposal_terms(t, span_rule(t))), "explicit TEST enrollment")
        genesis = deepcopy(t.f.genesis)
        genesis[ct.FIELD]["profile"] = "unsupported"
        with self.assertRaisesRegex(ledger.LedgerError, "TEST continuity schedule"):
            ct.configure(genesis)

    def test_competing_ratified_cases_have_certified_terminal_records(self):
        t = self.t
        a, b, *_ = t.reviewers
        t.seal(t.amendment("publish", t.terms([a], delay=5)))
        first, = t.current()["pending"]
        t.seal(t.amendment("publish", t.terms([b], delay=4)))
        second, = set(t.current()["pending"]) - {first}
        t.now = t.current()["pending"][second]["notice"]
        t.seal(t.amendment("ratify", first))
        t.seal(t.amendment("ratify", second))
        t.seal(t.amendment("activate", first))
        self.assertEqual(t.current()["dispositions"], {
            first: dict(height=5, status="activated"), second: dict(height=5, status="superseded")})
        t.reject(t.amendment("activate", second), "no such active proposal")
        t.office.replay()
