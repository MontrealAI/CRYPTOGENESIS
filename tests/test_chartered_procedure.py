"""Rehearse changing the verification algorithm alongside actual TEST liabilities."""
from copy import deepcopy
from unittest import TestCase

from cryptogenesis import (chartered_procedure as cp, chartered_test as ct, codec,
                           founder_authority as fa, founder_continuity as fc, ledger, wallet)
from tests import test_chartered_test as charter, test_chartered_obligations as obligations
from tests.test_chartered_span import span_rule, replace_seat
from sovereign_compute import native

# Full agreement, joint coverage, and non-overlapping coverage. Programs are
# proposal data. The interpreter has no names, IDs or branches for these rules.
BOTH = [["nand", 0, 1], ["nand", 2, 2]]
UNION = [["nand", 0, 0], ["nand", 1, 1], ["nand", 2, 3]]
PARTITION = [["nand", 0, 1], ["nand", 0, 2], ["nand", 1, 2], ["nand", 3, 4]]
ROLES = dict(operators=["operator-a", "operator-b"], owners=["founder", "worker", "reviewer", "arbiter"])


class Programs(TestCase):
    def test_exhaustive_against_direct_specifications(self):
        for a in range(1, 256):
            for b in range(1, 256):
                self.assertEqual(cp.accepts(BOTH, [a, b]), a == b == 255)
                self.assertEqual(cp.accepts(UNION, [a, b]), a | b == 255)
                self.assertEqual(cp.accepts(PARTITION, [a, b]), a ^ b == 255)

    def test_bounded_program_and_inputs(self):
        for code in ([], BOTH * 33, [["nand", 0, 2]], [["mask", 1, True]],
                     [["rotate", 0, 8]], [["set-balance", 0, 1]], [["nand", -1, 1]]):
            with self.assertRaises(ledger.LedgerError):
                cp.accepts(code, [255, 255])
        for reports in ([1], [1, False], [0, 255], [256, 1]):
            with self.assertRaises(ledger.LedgerError):
                cp.accepts(UNION, reports)
        self.assertTrue(cp.accepts([["mask", 0, 255], ["rotate", 2, 1]], [255, 1]))


class SignedTrial:
    # Mixin used only by the full funded history.
    def amendment(self, *args, **kwargs):
        item = super().amendment(*args, **kwargs)
        item["proof"][cp.FIELD] = {
            role: {n: self.f.sign(n, cp.message(item["body"], role, n)) for n in participants}
            for role, participants in ROLES.items()
        }
        return item


class SignedEvidence(obligations.CharteredObligations):
    class trial_type(SignedTrial, charter.CharterTrial):
        pass

    def configure_origin(self, genesis):
        f = self.f
        for name in ROLES["operators"]:
            f.keys[name] = wallet.new_keys(f.crypto, ledger.PQ_ONLY_ALGORITHMS)
            genesis["accounts"][name] = dict(balance=0, policy=ledger.make_policy(f.keys[name].values()))
        genesis[fa.FIELD][fc.CHARTER] = cp.CHARTER
        genesis[ct.FIELD][cp.FIELD] = ROLES

    def transitions(self):
        t, f = self.trial, self.f
        self.assertEqual(t.current()["instrument"], cp.CONSTITUTION)
        original = f.chain.state
        a, b, c, d = t.reviewers
        for rev, (rule, code, reports, accept, refuse) in enumerate((
                ([a], BOTH, [15, 240], [255, 255], [15, 240]),
                (span_rule(t), UNION, [255, 255], [15, 240], [1, 1]),
                ([b], PARTITION, [31, 240], [15, 240], [255, 255])), 1):
            voters = [b, c, d] if rev == 3 else [a, b, c]
            successor = dict(vm=cp.VM, program=code, policy=codec.digest("disposable-policy", code),
                             accept=accept, refuse=refuse)
            terms = t.terms(rule, delay=7 if rev == 2 else 4)
            terms.update(verification=successor, reports=reports)
            terms.update(cp.bindings(t.current(), rule, successor, ROLES))
            if rev == 1:
                for bad, reason in ((dict(terms, migration=f.evidence), "bindings"),
                                    (dict(terms, verification=dict(successor, vm="unknown")), "unsupported"),
                                    (dict(terms, verification=dict(successor, refuse=accept)), "both acceptance")):
                    t.reject(t.amendment("publish", bad), reason)
            if rev == 2:
                # The proposed program would admit these reports. The installed one refuses.
                t.reject(t.amendment("publish", dict(terms, reports=accept)), "predecessor refused")
            if rev == 3:
                # Same reports, distinct answers. Only the installed second rule decides.
                self.assertFalse(cp.accepts(BOTH, reports))
                self.assertTrue(cp.accepts(UNION, reports))
                self.assertFalse(cp.accepts(PARTITION, reports))
                t.reject(t.amendment("publish", terms), "predecessor vote")
            t.seal(t.amendment("publish", terms, voters))
            key, = t.current()["pending"]
            notice = t.current()["pending"][key]["notice"]
            t.seal(t.payment())
            self.assertEqual(t.current()["pending"][key]["notice"], notice)
            t.now = notice - 1
            t.reject(t.amendment("ratify", key, voters), "fourteen")
            t.now = notice
            vote = t.amendment("ratify", key, voters)
            t.seal(vote)
            if rev == 2:
                replace_seat(t)
                t.seal(t.amendment("ratify", key, voters))
                self.assertEqual(t.current()["pending"][key]["notice"], notice)
            before = f.chain.state
            tx = t.amendment("activate", key, voters)
            if rev == 1:
                f.chain.prepare_block([tx], timestamp=t.now)
                self.assertEqual(t.current()["revision"], 0)
            if rev == 2:
                for role in ROLES:
                    missing = deepcopy(tx)
                    missing["proof"][cp.FIELD][role].popitem()
                    t.reject(missing, "missing")
                stale = deepcopy(tx)
                stale["proof"][cp.FIELD] = vote["proof"][cp.FIELD]
                t.reject(stale, "signature")
                self.recover_activation(tx)
            else:
                t.seal(tx)
            self.assertEqual((rev, successor), (t.current()["revision"], t.current()["verification"]))
            after = f.chain.state
            self.assertEqual(before["accounts"], after["accounts"])
            self.assertEqual(original["compute"], after["compute"])
            self.assertEqual(native.locked_supply(after), 30)
