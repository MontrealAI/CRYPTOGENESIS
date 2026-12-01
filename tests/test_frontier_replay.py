"""Verify receipt linkage and bounded reopening of defensive research objectives."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from cryptogenesis.assurance_requalification import PINS as ASSURANCE_SOURCE_ROUTES
from cryptogenesis.frontier_replay import PORTFOLIO, replay
from cryptogenesis.public_observations import PUBLIC_SOURCES
from cryptogenesis.research_storage import retain, retained, sha256
from cryptogenesis.source_monitor import poll


def observation(content):
    return {"status": "observed", "sha256": sha256(content), "bytes": len(content)}


def fixture(observer):
    first_payload, revised_payload = b"fixture publication A", b"fixture publication B"
    first = poll(observer, fetch=lambda _: observation(first_payload))
    unavailable = poll(observer, fetch=lambda _: {"status": "unavailable", "error": "fixture outage"})
    target = PUBLIC_SOURCES["nist_pq_signatures_round_3"]
    after = poll(observer, fetch=lambda url: observation(revised_payload if url == target else first_payload))
    return first, unavailable, after


class FrontierReplayTests(unittest.TestCase):
    def test_source_change_reopens_dependent_questions_and_keeps_other_blockers(self):
        mapped_sources = set().union(*(set(item["sources"]) for item in PORTFOLIO.values()))
        self.assertEqual(set(PUBLIC_SOURCES), mapped_sources | ASSURANCE_SOURCE_ROUTES.keys())
        for source in ("cirg_statement_001", "anthropic_lattice_readme"):
            self.assertEqual({name for name, item in PORTFOLIO.items() if source in item["sources"]},
                             {"independent-third-pq-family", "recover-after-pq-family-loss"})
        self.assertEqual({name for name, item in PORTFOLIO.items() if "ietf_scitt_mmr_receipts" in item["sources"]},
                         {"independent-witness-operation"})
        with tempfile.TemporaryDirectory() as work:
            observer, output = Path(work) / "observer", Path(work) / "research"
            first, unavailable, after = fixture(observer)
            cursor_bytes = (observer / "cursor.json").read_bytes()
            result = replay(observer, output, after["advisory"])
            decisions = result["objectives"]
            reopened = {name for name, item in decisions.items() if item["review_status"] == "reopened"}
            self.assertEqual(reopened, {"independent-third-pq-family", "recover-after-pq-family-loss"})
            self.assertEqual(decisions["independent-witness-operation"]["review_status"], "unchanged")
            self.assertTrue(all(item["blocker_status"] == "unresolved" for item in decisions.values()))
            self.assertFalse(result["approval_authority"])
            self.assertEqual(result["observations"]["before"], unavailable["observation"])
            self.assertEqual(result["observations"]["after"], after["observation"])
            changed = result["changes"]["nist_pq_signatures_round_3"]
            self.assertEqual(changed["prior_successful_receipt"], first["observation"])
            self.assertEqual(changed["previous_sha256"], sha256(b"fixture publication A"))
            self.assertEqual(changed["observed_sha256"], sha256(b"fixture publication B"))
            self.assertEqual(result, replay(observer, output, after["advisory"]))
            self.assertEqual(len(list((output / "frontier-replays").iterdir())), 1)
            self.assertEqual((observer / "cursor.json").read_bytes(), cursor_bytes)

            command = [sys.executable, "-m", "cryptogenesis.frontier_replay", "--state", str(output)]
            rerun = subprocess.check_output([*command, "--observer-state", str(observer),
                                             "--advisory", after["advisory"]], timeout=5)
            exported = subprocess.check_output([*command, "--show-replay", result["replay_receipt"]], timeout=5)
            self.assertEqual(json.loads(rerun), result)
            self.assertEqual(json.loads(exported), result)

    def test_cooccurring_revisions_keep_each_affected_source(self):
        with tempfile.TemporaryDirectory() as work:
            observer, output = Path(work) / "observer", Path(work) / "research"
            sources = ("nist_fips_204", "openssl_35_advisories")
            revised_urls = {PUBLIC_SOURCES[name] for name in sources}
            poll(observer, fetch=lambda _: observation(b"fixture starting content"))
            after = poll(observer, fetch=lambda url: observation(b"fixture revision" if url in revised_urls
                                                                  else b"fixture starting content"))
            result = replay(observer, output, after["advisory"])
            self.assertEqual(set(result["changes"]), set(sources))
            objectives = result["objectives"]
            self.assertEqual(objectives["verification-provider-continuity"]["changed_sources"], list(sources))
            self.assertEqual(objectives["recover-after-pq-family-loss"]["changed_sources"], ["nist_fips_204"])
            self.assertEqual(objectives["independent-third-pq-family"]["review_status"], "unchanged")

    def test_rejects_inconsistent_even_if_content_addressed_advisory(self):
        with tempfile.TemporaryDirectory() as work:
            observer, output = Path(work) / "observer", Path(work) / "research"
            first, _, after = fixture(observer)
            store = observer / "advisories"
            advisory = retained(store, after["advisory"])
            source = "nist_pq_signatures_round_3"
            changed = advisory["changed_sources"][source]
            alternative = {**changed, "previous_sha256": "1" * 64}
            wrong_digest = retain(store, {**advisory, "changed_sources": {source: alternative}})
            with self.assertRaisesRegex(ValueError, "disagrees with the verified source observations"):
                replay(observer, output, wrong_digest)
            wrong_before = retain(store, {**advisory, "observations": {
                **advisory["observations"], "before": first["observation"],
            }})
            with self.assertRaisesRegex(ValueError, "not linked"):
                replay(observer, output, wrong_before)
            privileged = retain(store, {**advisory, "approval_authority": True})
            with self.assertRaisesRegex(ValueError, "without approval authority"):
                replay(observer, output, privileged)
            self.assertFalse(output.exists())

    def test_rejects_modified_observer_bytes_before_writing(self):
        with tempfile.TemporaryDirectory() as work:
            observer, output = Path(work) / "observer", Path(work) / "research"
            first, _, after = fixture(observer)
            damaged = observer / "source-observations" / (first["observation"] + ".json")
            damaged.write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "content verification"):
                replay(observer, output, after["advisory"])
            with self.assertRaisesRegex(ValueError, "outside the read-only observer state"):
                replay(observer, observer / "research", after["advisory"])
            self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
