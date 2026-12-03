"""Compatibility and prospective-policy controls for the populated reward qualification."""
from gzip import open as gzip_open
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from cryptogenesis import wallet
from cryptogenesis.codec import digest
from qualification import native_account_expansion as accounts, populated_continuity as continuity
from qualification import populated_frontier_capture as awards
from sovereign_compute import frontier_capture as capture, native_jobs


class PopulatedFrontierCapture(TestCase):
    source = "9" * 40
    prior = digest("test-prior", 1)
    anchor = {"chain_id": digest("test-chain", 0), "block_id": digest("test-tip", 20),
              "height": 20, "state_root": digest("test-root", 20)}

    def test_enrollment_is_explicit_and_preserves_the_legacy_profile(self):
        genesis = {"accounts": {"sponsor-0": {}}}
        continuity.enroll(genesis)
        legacy = dict(genesis["native_compute"])
        self.assertNotIn(native_jobs.BOUND_FIELD, legacy)
        awards.enroll(genesis)
        self.assertEqual(genesis["native_compute"], {**legacy, native_jobs.BOUND_FIELD: native_jobs.BOUND_PROFILE})

    def test_commissions_freeze_distinct_awards_and_the_recovered_subject(self):
        terms = awards.charter(self.anchor, self.source, 32776, 14, self.prior)
        self.assertEqual(terms["mandate"]["owner"], "member-0032762")
        ids = []
        for name, minimum, principal in zip(awards.CASES, (1, 2), (17, 5), strict=True):
            a = terms["agreements"][name]
            self.assertEqual((a["route"], a["source"], a["amount"]), (capture.BOUND_ROUTE, self.source, principal))
            self.assertEqual(len({a[p] for p in capture.PRINCIPALS}), 4)
            policy = terms["policies"][name]
            self.assertEqual(policy["criterion"], awards.pin("criterion", [terms["mandate"]["acceptance"], minimum]))
            self.assertEqual(a["policy"], capture.policy_id(policy))
            self.assertEqual(a["rights"], capture.rights_id(terms["rights"]))
            ids.append(capture.job_id(a))
        self.assertNotEqual(*ids)
        moved = awards.charter({**self.anchor, "height": 21}, self.source, 32776, 14, self.prior)
        self.assertNotEqual(awards.governance_evidence(terms), awards.governance_evidence(moved))

    def test_same_observation_authenticates_opposite_threshold_verdicts(self):
        terms = awards.charter(self.anchor, self.source, 31, 14, self.prior)
        observation = {"proof_balance": "1", "proof_bytes": 100}
        for case in awards.CASES:
            a = terms["agreements"][case]
            opening, verdict = awards.disclosure(terms, case, {}, observation, "a" * 64)
            self.assertEqual(verdict["approve"], case == awards.CASES[0])
            self.assertEqual(verdict["evidence"], capture.evidence_id(a, opening, "a" * 64))
            reopened, _ = awards.disclosure(terms, case, {}, {**observation, "proof_balance": "2"}, "a" * 64)
            self.assertNotEqual(capture.evidence_id(a, reopened, "a" * 64), verdict["evidence"])

    def test_verifier_rejects_both_protocol_mismatches_before_recovery(self):
        plan = {"marks": {"before": self.anchor}, "actions": {}, "capture": {}, "population": 31}
        with TemporaryDirectory() as temp:
            path = Path(temp)
            for schema, source in ((awards.PROFILE, None), (None, self.source)):
                selected = {**plan, "schema": schema} if schema else plan
                wallet.write_json(path / "continuity.json", selected, replace=True)
                with self.assertRaisesRegex(ValueError, "matching populated campaign"):
                    continuity.verify(path, {}, {}, {}, 31, None, candidate_source=source)

    def test_v2_refuses_an_unreported_adverse_phase(self):
        study = {"schema": awards.PROFILE, "charter": {}, "stages": {}, "proof": {}, "observation": {},
                 "disclosures": dict.fromkeys(awards.CASES), "certificates": dict.fromkeys(awards.CASES)}
        for case in awards.CASES:
            study["stages"][case] = dict.fromkeys(("commission", *awards.PHASES[case]))
        study["stages"][awards.CASES[1]]["accept"] = {}
        with self.assertRaisesRegex(ValueError, "adds a funded phase"):
            awards.Audit(study, self.source, 20, self.prior)

    def test_sharded_reader_rejects_trailing_bytes_at_the_pinned_height(self):
        with TemporaryDirectory() as temp:
            path = Path(temp)
            (path / "seals").mkdir()
            with gzip_open(path / "seals/00000.jsonl.gz", "wb") as stream:
                stream.write(b'{"valid":true}\ntrailing')
            rows = accounts.sealed_blocks(path, 1)
            self.assertEqual(next(rows), {"valid": True})
            with self.assertRaisesRegex(ValueError, "extra data"):
                next(rows)
