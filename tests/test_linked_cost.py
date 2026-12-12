"""Signed admission, bounded coalescing and adverse accounting controls."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from cryptogenesis import ledger, wallet
from qualification.unified_rules import StandardNativeLedger
from scripts.scale_test import linked_cost as cost
from sovereign_compute import batch_campaign, job_cohort, native


class JobStages(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.crypto, _, cls.keys, cls.genesis = batch_campaign.material()
        cls.chain = StandardNativeLedger(dict(cls.genesis, native_compute=cost.POLICY), cls.crypto)

    def signed(self, k=0, action="job_commission", consent=True, job=None):
        actor, inputs = batch_campaign.commands(action, k, self.genesis)
        if job is not None:
            inputs["job"] = job
        payload = dict(action=action, input=inputs)
        if consent:
            payload["batch"] = True
        body = self.chain.transaction("compute", actor, payload)
        return ledger.envelope(body, wallet.sign_message(self.crypto, self.keys[actor], ledger.tx_message(body)))

    def test_matches_native_validation_in_both_modes(self):
        intents = [self.signed(0), self.signed(1)]
        for group in (intents, intents[:1], intents[::-1], [self.signed(0, consent=False)]):
            result = job_cohort.prepare_stage(self.chain, group)
            self.assertEqual(result["transactions"], group)
        self.assertEqual(self.chain.height, 0)

    def test_refuse_changed_scope_stage_signature_and_sender(self):
        left, right = self.signed(0), self.signed(1)
        variants = [[], [left, right, self.signed(2)], [left, left],
                    [left, self.signed(1, consent=False)], [left, self.signed(1, "job_submit")],
                    [left, self.signed(1, job="verification-0")], [{}]]
        for suite in ledger.PQ_ONLY_ALGORITHMS:
            altered = deepcopy(right)
            del altered["signatures"][suite]
            variants.append([left, altered])
        for pair in variants:
            with self.assertRaises(ledger.LedgerError):
                job_cohort.prepare_stage(self.chain, pair)
        legacy = StandardNativeLedger(dict(self.genesis,
            native_compute=dict(profile=native.PROFILE, base_fee=3, fuel_price=1)), self.crypto)
        with self.assertRaisesRegex(ledger.LedgerError, "Compute v2"):
            job_cohort.prepare_stage(legacy, [left])
        self.assertEqual(self.chain.height, 0)


class JobAccounting(TestCase):
    def setUp(self):
        self.blocks, self.paid = [], []
        for wave in range(cost.WAVES):
            for slot in range(2):
                due = wave*cost.STEP
                ids = [f"sort-{slot}-{wave}-{k}" for k in range(2)]
                for i, phase in enumerate(job_cohort.STAGES):
                    self.blocks.append(dict(jobs=ids, wave=wave, slot=slot, block_ns=10, stage_ns=12,
                                            begin_ns=due+20*i, phase=phase, tip=i, height=wave*5+i+1,
                                            relay=dict(fallback=(wave, slot, phase) == (1, 0, "job_review"))))
                self.paid.extend(dict(job=job, slot=slot, wave=wave, due_ns=due, begin_ns=due, tip=4,
                                      height=wave*5+5, payout_ns=due+100) for job in ids)

    def score(self):
        return cost.score(self.blocks, self.paid, 2, 1000, cost.LIMITS["recovery_ns"])

    def test_drain_excluded(self):
        before = self.score()
        self.assertEqual(before["cutoff"], 16)
        self.assertFalse(before["flags"])
        self.paid[-1]["payout_ns"] = cost.WAVES*cost.STEP+1
        late = self.score()
        self.assertEqual(late["cutoff"], 15)
        self.assertEqual(late["confirmed"], 16)
        self.assertEqual(late["after_drain"], 0)
        self.assertEqual(late["outstanding_by_quarter"], [0, 0, 0, 1])
        self.assertEqual(late["flags"], ["late", "growth"])

    def test_duplicate_and_incomplete_history_refused(self):
        self.paid.append(self.paid[-1])
        with self.assertRaises(ledger.LedgerError):
            self.score()
        self.paid.pop()
        self.blocks[-1]["phase"] = "job_accept"
        with self.assertRaises(ledger.LedgerError):
            self.score()

    def test_provider_disappearance_and_wrong_backup(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            expected = sha256(b"public").hexdigest()
            (root/"other").write_bytes(b"public")
            self.assertEqual(cost.fetch(root/"missing", root/"other", expected), (b"public", True))
            (root/"other").write_bytes(b"changed")
            with self.assertRaises(ledger.LedgerError):
                cost.fetch(root/"missing", root/"other", expected)

    def test_no_tail_or_recovery_regression_credit(self):
        arms = [dict(mode=mode, width=width, score=self.score(), recovery_ns=100)
                for mode, width in cost.ORDER]
        for candidate in arms[1:3]:
            candidate["score"]["cpu_ns_per_confirmed"] /= 2
            candidate["score"]["scheduled_ns"]["p99"] += 1
            candidate["recovery_ns"] += 1
        for result in cost.assess(arms).values():
            self.assertFalse(result["favorable"])
            self.assertEqual(result["flags"], ["scheduled_ns_p99_regression", "recovery_regression"])


class ExtendedWindow(TestCase):
    def test_schedule_is_separate_and_cutoff_is_strict(self):
        self.addCleanup(cost.select_profile)
        cost.select_profile(True)
        self.assertEqual(cost.ORDER, (("parallel", 1), ("parallel", 2)))
        self.assertEqual(cost.STEP*cost.WAVES, 120_000_000_000)
        fixture = JobAccounting("test_drain_excluded")
        fixture.setUp()
        fixture.paid[-1]["payout_ns"] = cost.STEP*cost.WAVES
        self.assertEqual(fixture.score()["cutoff"], 80)
        fixture.paid[-1]["payout_ns"] += 1
        result = fixture.score()
        self.assertEqual(result["cutoff"], 79)
        self.assertEqual(len(result["outstanding_by_wave"]), 20)
        self.assertEqual(result["outstanding_by_quarter"], [0, 0, 0, 1])
