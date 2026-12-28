"""Disposable opening TEST only. Synthetic findings and time, no Compute or live authority.
Run python -m unittest tests.test_founder_inheritance. Set OMEGA_TRIAL_OUT to a new
directory to retain public replay inputs. Never export the signing fixture.
"""
import os
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import unittest

from cryptogenesis import (atomic_continuity as ac, chartered_test as ct, codec,
                           founder_authority as fa, chartered_procedure as cp,
                           continuity_machine as vm, ledger, wallet, sov_constitution as sov)
from tests import test_opening_continuity as opening, test_chartered_procedure as signed
from tests.test_chartered_span import span_rule
from tests import test_atomic_continuity as atomic


class Inheritance(unittest.TestCase):
    def test_origin_and_three_decisions(self):
        class Trial(signed.SignedEvidence.trial_type):
            pass

        Trial.setUpClass()
        t = Trial()
        t.setUp()
        f = t.f
        g = f.genesis
        g[ct.FIELD].update(profile=ct.EXTENDED, enforce_coverage=True)
        for name in ("worker", "reviewer", "arbiter"):
            f.keys[name] = wallet.new_keys(f.crypto, ledger.PQ_ONLY_ALGORITHMS)
            g["accounts"][name] = dict(balance=0, policy=ledger.make_policy(f.keys[name].values()))
        setup = opening.Candidate("test_incompatible_dispositions")
        setup.f, setup.trial = f, t
        setup.configure_origin(g)
        g[fa.FIELD][ac.BOOK] = Trial.fixture.make_book(ac.origin(g), "a", f.founder, 1, opening=True)
        self.assertEqual(t.current()["instrument"], cp.V333_CONSTITUTION)
        t.reject(f.control(dict(decision="panel_restore_governor")), "opening review cannot replace governors")
        self.assertEqual(g[fa.FIELD][opening.fc.CHARTER], cp.V333_CHARTER)
        self.assertEqual(sov.OPENING_ATOMS * dict(sov.ALLOCATION_BPS)["founder"] // 10000,
                         52_200_000 * 10**9)
        a, b, c, d = t.reviewers
        changes = [
            ([a], cp.VM, signed.BOTH, [255, 255], [15, 240], [15, 240]),
            (span_rule(t), vm.LINEAR, dict(weights=[1, 1], target=300),
             [100, 200], [255, 255], [255, 255]),
            ([b], vm.LINEAR, dict(weights=[2, 1], target=7),
             [2, 3], [100, 200], [100, 200]),
        ]
        for rev, (vote, kind, program, yes, no, reports) in enumerate(changes, 1):
            old = t.current()
            voters = [b, c, d] if rev == 3 else [a, b, c]
            successor = dict(vm=kind, program=program, policy=codec.digest("trial", program),
                             accept=yes, refuse=no)
            terms = t.terms(vote)
            terms.update(instrument=codec.digest("trial-text", [old["instrument"], vote, successor]),
                         verification=successor, reports=reports)
            terms.update(vm.bindings(old, vote, successor, signed.ROLES))
            self.assertFalse(vm.evaluate(successor, reports))
            if rev > 1:
                t.reject(t.amendment("publish", dict(terms, reports=yes), voters), "predecessor refused")
            t.seal(t.amendment("publish", terms, voters))
            key, = t.current()["pending"]
            notice = t.current()["pending"][key]["notice"]
            t.seal(t.payment())
            t.now = notice - 1
            t.reject(t.amendment("ratify", key, voters), "fourteen")
            t.now = notice
            ratified = t.amendment("ratify", key, voters)
            t.seal(ratified)
            tx = t.amendment("activate", key, voters)
            before = f.chain.state
            for missing in ("signatures", "approvals"):
                bad = deepcopy(tx)
                bad[missing] = {}
                t.reject(bad, "signature|quorum|approval|signer")
            for role in ("owners", "operators", "participants", "reviewers"):
                bad = deepcopy(tx)
                proofs = bad["proof"]
                (proofs[cp.FIELD] if role in signed.ROLES else proofs)[role].popitem()
                t.reject(bad, "missing|signature|quorum|signer|vote|approval|reviewer")
            stale = deepcopy(tx)
            stale["signatures"] = ratified["signatures"]
            t.reject(stale, "signature")
            block = t.seal(tx, commit=False)
            short = deepcopy(block)
            short["certificate"].popitem()
            with self.assertRaises(ledger.LedgerError):
                f.chain.commit(short)
            self.assertEqual(before, f.chain.state)
            f.chain.commit(block)
            f.blocks.append(block)
            self.assertEqual(before["accounts"], f.chain.state["accounts"])
            self.assertEqual((rev, successor), (t.current()["revision"], t.current()["verification"]))
        self.assertEqual(12, f.chain.height)
        from tests.test_chartered_recovery import RecoveryRenewal
        t.seal(f.control(dict(decision="veto", action=f.payment(payee="payee-1"), evidence=f.evidence)))
        stable = f.chain.state
        sid = t.office.find("as")
        t.seal(f.activate_designation(sid, "asw", "as", event="temporary-incapacity"))
        veto, = stable[fa.FIELD]["vetoes"]
        t.reject(f.control(dict(decision="withdraw_veto", effect=veto), signed_by="as"), "undisputed")
        t.reject(t.office.transfer("ap","retirement","b"), "restored active holder")
        t.seal(f.continuity_decision(opening.fc.RESTORE, sid, "asw", recipient=f.founder, case=sid))
        recovery = RecoveryRenewal()
        recovery.trial, recovery.f = t, f
        t.reject(recovery.recover(), "complete next-height coverage")
        self.assertTrue(t.current()["coverage_gap"])
        t.reject(f.control(dict(decision="resume")), "restore continuity coverage")
        # Restore the consumed stewardship route independently before recovery.
        parties = dict(recipient="next-regent", witness="regency-attestor",
                       post_window_witness="regency-late")
        for name in parties.values():
            f.keys[name] = wallet.new_keys(f.crypto, ledger.PQ_ONLY_ALGORITHMS)
            f.policies[name] = ledger.make_policy(f.keys[name].values())
        plan = dict(mode="stewardship", identity=parties["recipient"],
                    events=["temporary-incapacity"], priority=0, payment_intents=[],
                    evidence=f.evidence, not_before=f.chain.height+2, through_height=65,
                    policy=f.policies[parties["recipient"]], witness_policy=f.policies[parties["witness"]],
                    post_window_witness_policy=f.policies[parties["post_window_witness"]])
        payload = dict(decision=opening.fc.ENROLL, parent=f.chain.tip, replaces=None, designation=plan)
        body = f.chain.transaction(fa.KIND, f.founder, payload)
        proof = {role:f.sign(name,fa.possession_message(body)) for role,name in parties.items()}
        msg = fa.message(body)
        t.seal(ledger.envelope(body,f.sign(f.founder,msg),proof,f.approvals(msg)))
        self.assertFalse(t.current()["coverage_gap"])
        t.seal(recovery.recover())
        self.assertFalse(t.current()["coverage_gap"])
        t.reject(f.control(dict(decision="resume")), "signature")
        self.assertEqual(f.founder, f.chain.state[fa.FIELD]["identity"])
        for who, event, prefix in (("ap","death","b"), ("bp","permanent-incapacity","c"),
                                   ("cp","retirement","d")):
            t.seal(t.office.transfer(who, event, prefix))
            self.assertEqual(who, f.chain.state[fa.FIELD]["identity"])
            self.assertEqual(stable["accounts"], f.chain.state["accounts"])
            self.assertEqual(stable[fa.FIELD]["vetoes"], f.chain.state[fa.FIELD]["vetoes"])
            self.assertEqual(t.current()["revision"], 3)
        self.assertEqual(f.chain.height, 20)
        if os.getenv("OMEGA_TRIAL_OUT"):
            root = Path(os.environ["OMEGA_TRIAL_OUT"])
            root.mkdir()
            for name, obj in [("origin", g)] + [(f"block-{i:02}", b) for i, b in enumerate(f.blocks, 1)]:
                raw = codec.canonical(obj)
                (root / name).write_bytes(raw)
                print(name, sha256(raw).hexdigest())
            print("tip", f.chain.tip, "state", f.chain.state_commitment())

    def test_steward_cannot_release_veto_or_extend(self):
        class Office(atomic.AtomicOffice):
            pass

        Office.setUpClass()
        office = Office()
        office.setUp()
        f = office.f
        f.decide("veto", f.payment(payee="payee-1"))
        veto, = f.chain.state[fa.FIELD]["vetoes"]
        sid = office.find("as")
        def mandate():
            return f.activate_designation(sid, "asw", "as", event="temporary-incapacity")
        f.certify(mandate())
        f.assert_refused(mandate(), "restored active holder")
        f.assert_refused(f.control(dict(decision="withdraw_veto", effect=veto),
                                   signed_by="as"), "undisputed")
        f.assert_refused(office.transfer("ap", "retirement", "b"), "restored active holder")
        self.assertIn(veto, office.replay().state[fa.FIELD]["vetoes"])
