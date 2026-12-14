"""D2/D5/D9. Disposable credentials and a simulated clock on the excluded TEST profile."""
from copy import deepcopy
from unittest import TestCase

from cryptogenesis import atomic_continuity as ac, codec, founder_authority as fa, founder_continuity as fc
from tests import test_chartered_test as trials


class RecoveryRenewal(TestCase):
    @classmethod
    def setUpClass(cls):
        class Fixture(trials.CharterTrial):
            pass
        cls.fixture = Fixture
        Fixture.setUpClass()

    def setUp(self):
        self.trial = self.fixture()
        self.trial.setUp()
        from tests.test_chartered_span import enroll
        enroll(self.trial)
        self.f = self.trial.f

    def recover(self, signer="ar", witness="arw", *, holder=None, recipient="rotated-founder",
                change=None, omit=None, event="credential-loss"):
        t, f = self.trial, self.f
        key = t.office.find(f.founder)
        replacement = deepcopy(t.office.plans()[key])
        roles = dict(recipient=recipient, witness="contingency-witness", post_window_witness="after-window-witness")
        replacement.update(policy=f.policies[recipient], witness_policy=f.policies[roles["witness"]],
                           post_window_witness_policy=f.policies[roles["post_window_witness"]],
                           not_before=f.chain.height + 2, through_height=f.chain.height + 50, **(change or {}))
        payload = dict(decision=fc.ACTIVATE, parent=f.chain.tip, designation=key, event=event,
                       evidence=f.evidence, displaced=[], fallback_evidence=None, continuity_book={})
        body = f.chain.transaction(fa.KIND, f.founder, payload)
        root = ac.challenge(ac.handoff(body), [replacement])
        proof = {role: f.sign(name, ac.message(root, "accept", 0)) for role, name in roles.items()}
        if omit:
            proof[omit] = {}
        payload[ac.BOOK] = dict(replacement=replacement, acceptance=proof,
                                holder=f.sign(holder or signer, ac.message(root, "recovered-holder")))
        return f.control(payload, signed_by=witness, proof_by=signer, committee=True)

    def test_held_last_height_then_two_losses_and_succession(self):
        t, f = self.trial, self.f
        t.short_book()
        key, event = t.dispute()
        old = deepcopy(t.office.plans())
        del old[key]
        t.seal(t.payment())
        t.now += 10
        private = f.chain.state["accounts"]["founder"]
        tx = self.recover(event=event)
        sealed = t.seal(tx, commit=False)
        f.chain = t.office.replay()
        self.assertIn(key, t.office.plans())
        f.chain.commit(sealed)
        f.blocks.append(sealed)
        self.assertNotIn(key, t.office.plans())
        self.assertEqual(old, {k: p for k, p in t.office.plans().items() if p["mode"] != "recovery"})
        self.assertFalse(t.current()["coverage_gap"])
        t.reject(tx, "stale|nonce")
        t.reject(f.control(dict(decision="resume")), "signature")
        t.seal(self.recover("rotated-founder", "contingency-witness", recipient="designated-successor",
                            event="credential-compromise"))
        recovered = t.office.replay().state[fa.FIELD]
        self.assertEqual((f.founder, 3, []), (recovered["identity"], recovered["generation"],
                                             recovered["former_holders"]))
        self.assertTrue(ac.covered(recovered, f.chain.height + 1))
        self.assertFalse(t.current()["coverage_gap"])
        t.reject(f.control(dict(decision="resume"), signed_by="ar"), "signature")
        t.seal(t.office.transfer("ap", "death", "b"))
        chain = t.office.replay()
        self.assertEqual(("ap", 4), (chain.state[fa.FIELD]["identity"], chain.state[fa.FIELD]["generation"]))
        self.assertEqual(private, chain.state["accounts"]["founder"])

    def test_renewal_requires_separate_assent_proofs_and_original_scope(self):
        t, f = self.trial, self.f
        t.reject(self.recover(holder=f.founder), "signature")
        t.reject(self.recover(witness="arl"), "signature")
        t.reject(self.recover(recipient="arw"), "witnesses")
        t.reject(self.recover(recipient=f.founder), "reserved")
        t.reject(self.recover(change={"mode": "succession"}), "consumed recovery scope")
        t.reject(self.recover(change={"identity": "ap"}), "ineligible")
        for role in ("recipient", "witness", "post_window_witness"):
            t.reject(self.recover(omit=role), "possession|signature")
        tx = self.recover()
        tx["approvals"].popitem()
        t.reject(tx, "governor")
        self.assertEqual(1, f.chain.state[fa.FIELD]["generation"])
        self.assertEqual(4, len(t.office.plans()))

    def test_no_displacement_of_regency_or_unrelated_coverage_gap(self):
        t, f = self.trial, self.f
        key = t.office.find("as")
        t.seal(f.activate_designation(key, "asw", "as", event="temporary-incapacity"))
        t.reject(self.recover(), "outside stewardship")
        t.seal(f.continuity_decision(fc.RESTORE, key, "asw", recipient=f.founder, case=key))
        self.assertTrue(t.current()["coverage_gap"])
        t.reject(self.recover(), "complete next-height coverage")
        self.assertEqual(1, t.office.replay().state[fa.FIELD]["generation"])

    def test_unenrolled_v4_refuses_renewal(self):
        office = trials.fixtures.AtomicOffice
        office.setUpClass()
        t = self.trial
        t.office = office()
        t.office.setUp()
        self.f = t.f = t.office.f
        self.f.assert_refused(self.recover(), "continuity activation")

    def test_legal_deadline_holds_from_first_block_and_preserves_ordinary_work(self):
        t, f = self.trial, self.f
        t.seal(f.control(dict(decision="suspend")))
        t.now = f.genesis["continuity_test"]["legal_expiry"]
        t.reject(f.control(dict(decision="resume")), "restore continuity")
        t.seal(t.payment())
        self.assertTrue(t.current()["coverage_gap"])
        t.reject(self.recover(), "legal deadline")
        self.assertTrue(t.office.replay().state[fa.FIELD]["suspended"])

    def test_denied_route_no_longer_counts_toward_coverage(self):
        t, f = self.trial, self.f
        primary = t.office.find("ap")
        t.seal(f.continuity_decision(fc.HOLD, primary, "apw", case=None, event="death"))
        case = t.current()["dispute"]["case"]
        t.seal(f.continuity_decision(fc.RESOLVE, t.office.find("aa"), "aaw", case=case, upheld=[primary]))
        self.assertTrue(t.current()["coverage_gap"])
        t.reject(t.office.transfer("aa", "death", "g"), "opportunity closed")
        t.seal(t.office.transfer("ap", "death", "g"))
        self.assertFalse(t.office.replay().state[fa.FIELD][fc.FIELD]["coverage_gap"])

    def test_regency_expiry_clears_unused_permissions_without_restoring_office(self):
        t, f = self.trial, self.f
        t.seal(f.spending_envelope(f.payment(source="founder", payee="fees", amount=500), committee=False))
        first = f.payment(source="fees", amount=100)
        second = {**first, "nonce": first["nonce"] + 1}
        payload = t.office.transfer("ap", "death", "b")["body"]["payload"]
        book = payload[ac.BOOK]
        intents = [codec.digest("founder-exact-native-intent-v1", a) for a in (first, second)]
        book["plans"][3].update(through_height=5, payment_intents=intents)
        root = ac.challenge(ac.handoff(f.chain.transaction(fa.KIND, f.founder, payload)), book["plans"])
        for i, name in enumerate(("bp", "ba", "br", "bs")):
            m = ac.message(root, "accept", i)
            book["acceptances"][i] = dict(recipient=f.sign(name, m), witness=f.sign(name + "w", m),
                                          post_window_witness=f.sign(name + "l", m))
        t.seal(f.control(payload, signed_by="apw", proof_by="ap", committee=True))
        key = t.office.find("bs")
        t.seal(f.activate_designation(key, "bsw", "bs", event="temporary-incapacity"))
        t.seal(f.control(dict(decision=fc.AUTHORIZE, parent=f.chain.tip, designation=key, action=first,
                              evidence=f.evidence, through_height=5), signed_by="bs"))
        self.assertEqual(1, len(f.chain.state[fa.FIELD]["permits"]))
        self.assertEqual(1, len(t.current()["stewardship"]["remaining"]))
        t.seal(t.payment())
        self.assertEqual(dict(designation=key, remaining=[], expired_at=5), t.current()["stewardship"])
        self.assertFalse(f.chain.state[fa.FIELD]["permits"])
        t.reject(f.control(dict(decision="resume")), "restore continuity coverage")
        t.reject(f.spending_envelope(first), "effective certified founder approval")
        t.seal(f.continuity_decision(fc.RESTORE, key, "bsl", recipient="ap", case=key))
        self.assertIsNone(t.office.replay().state[fa.FIELD][fc.FIELD]["stewardship"])
