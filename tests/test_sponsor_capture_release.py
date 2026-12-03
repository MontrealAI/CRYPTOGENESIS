from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from cryptogenesis.wallet import write_json
from qualification import sponsor_capture_release as release
from qualification import populated_frontier_release, public_evidence
from sovereign_compute import frontier_capture, native_jobs
from tests.test_frontier_capture import agreement, pin, SOURCE


class SponsorCaptureRelease(unittest.TestCase):
    def test_public_campaign_requires_the_selected_genesis_and_distinct_job_form(self):
        head = {"height": 25}
        report = {"source": SOURCE, "head": head, "financial_authority": False, "rewards": release.EXPECTED_REWARDS,
                  "accounting": release.EXPECTED_ACCOUNTING, "licence": {"owner": "worker-0", "operator": "sponsor-2",
                  "paid_test_units": 7, "qualification": "exact-settled-job"}}
        with TemporaryDirectory() as temp:
            for bound in (False, True):
                root = Path(temp) / str(bound)
                root.mkdir()
                profile = {native_jobs.BOUND_FIELD: native_jobs.BOUND_PROFILE} if bound else {}
                write_json(root / "genesis.json", {"native_compute": profile})
                agreements = {reward: agreement(pin("chain"), reward) for reward in release.EXPECTED_REWARDS}
                if bound:
                    for document in agreements.values():
                        document["route"] = frontier_capture.BOUND_ROUTE
                write_json(root / "charter.json", {"agreements": agreements})
                ids = release.check_capture(root, head, report, SOURCE, bound=bound)
                self.assertEqual(len(set(ids.values())), 4)
                for reward, job in ids.items():
                    self.assertEqual(job, frontier_capture.job_id(agreements[reward]))
                    self.assertEqual(bool(native_jobs.BOUND_ID.fullmatch(job)), bound)
                with self.assertRaisesRegex(ValueError, "genesis"):
                    release.check_capture(root, head, report, SOURCE, bound=not bound)
                with self.assertRaisesRegex(ValueError, "custody"):
                    release.check_capture(root, head, {**report, "financial_authority": True}, SOURCE, bound=bound)
                receipts = {"receipts": {k: {"job": v} for k, v in ids.items()}}
                release.check_job_receipts(receipts, ids)
                receipts["receipts"]["FC-S"] = receipts["receipts"]["FC-D"]
                with self.assertRaisesRegex(ValueError, "Job IDs"):
                    release.check_job_receipts(receipts, ids)

    def test_retained_historic_head_matches_the_original_hosted_producer(self):
        self.assertEqual(release.checksum(release.RC5_PIN), release.RC5_HEAD)

    def test_populated_replays_compare_all_ledger_fields_and_retain_only_public_records(self):
        record = {"elapsed_ms": 19, "head": {"height": 4719},
                  "prospective_frontier": {"verification_proof_cpu_ns": 80, "custody": {"job_escrow": "52"}}}
        second = {**record, "elapsed_ms": 320,
                  "prospective_frontier": {**record["prospective_frontier"], "verification_proof_cpu_ns": 50}}
        self.assertEqual(populated_frontier_release.logical_report(record), populated_frontier_release.logical_report(second))
        second["prospective_frontier"]["custody"] = {"job_escrow": "0"}
        self.assertNotEqual(populated_frontier_release.logical_report(record), populated_frontier_release.logical_report(second))
        current, paths, optional = public_evidence.public_layout(populated_frontier_release.ASSET)
        older, historical_paths, historical_optional = public_evidence.public_layout("populated-continuity.zip")
        self.assertEqual(current, older | {"prospective-frontier.json", "frontier-interruption.json"})
        self.assertEqual((paths, optional), (historical_paths, historical_optional))
