"""Test source-to-claim qualification without importing publisher code."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from cryptogenesis import assurance_requalification as assurance
from cryptogenesis import continuum, public_observations, source_monitor
from cryptogenesis.research_storage import retained, sha256

OLD = assurance.NANODA_BASELINE
NEW = "7aa17cf6d5aca6a298db935f5a317076db2d1e25"


def publisher_ref(revision, *, whitespace=None):
    return json.dumps({"ref": "refs/heads/master", "object": {"type": "commit", "sha": revision}},
                      indent=whitespace).encode()


class AssuranceRequalificationTests(unittest.TestCase):
    def test_only_claims_that_use_the_checker_are_reopened(self):
        scope = assurance.qualification_scope(["nanoda"])
        self.assertEqual(scope["candidate_requires_requalification"], ["consensus-nanoda", "lattice-nanoda"])
        self.assertIn("consensus-lean-kernel", scope["unaffected_claims"])
        self.assertIn("historical-hosted-artifact-integrity", scope["unaffected_claims"])
        self.assertEqual(scope["bounded_checks"], ["frozen-consensus-replay", "frozen-lattice-replay"])

    def test_openssl_and_libsodium_have_distinct_claims(self):
        scope = assurance.qualification_scope(["openssl"])
        self.assertEqual(scope["candidate_requires_requalification"], [
            "historical-provider-replay", "native-peer-tls-qualification", "native-signer-correspondence",
        ])
        self.assertEqual(assurance.qualification_scope(["libsodium"])["candidate_requires_requalification"],
                         ["historical-provider-replay"])
        with self.assertRaises(ValueError):
            assurance.qualification_scope(["arbitrary-command"])

    def test_release_projection_filters_unrelated_and_unreleased_versions(self):
        published = [{"tag_name": value, "draft": draft, "prerelease": pre}
                     for value, draft, pre in [("openssl-4.1.1", False, False), ("openssl-3.5.9", False, False),
                                               ("openssl-3.5.10", False, False), ("openssl-3.5.99", True, False),
                                               ("openssl-3.5.98", False, True)]]
        self.assertEqual(assurance.publisher_revision("openssl_publisher_releases", json.dumps(published)),
                         "3.5.10")
        self.assertIsNone(assurance.publisher_revision("nanoda_publisher_ref", b'{"sha":"bad"}'))

    def test_normal_worker_queues_an_initial_candidate_and_ignores_metadata_changes(self):
        with TemporaryDirectory() as tmp:
            observer = Path(tmp) / "observer"
            worker = Path(tmp) / "worker"
            watched_url = public_observations.PUBLIC_SOURCES["nanoda_publisher_ref"]

            def cycle(data):
                def fetch(url):
                    if url == watched_url:
                        return {"status": "observed", "bytes": len(data), "sha256": sha256(data), "_payload": data}
                    return {"status": "unavailable", "error": "not part of this comparison"}
                source_monitor.poll(observer, fetch=fetch)
                return continuum.advance(observer, worker)

            first = cycle(publisher_ref(NEW))["requalifications"]
            self.assertEqual(len(first), 1)
            job = retained(worker / "requalifications", first[0]["request"])
            self.assertEqual(job["qualified_pin"], OLD)
            self.assertEqual(job["publisher_value"], NEW)
            self.assertFalse(job["approval_authority"])
            self.assertEqual(job["status"], "awaiting-pinned-candidate")
            self.assertEqual(cycle(publisher_ref(NEW, whitespace=2))["requalifications"], [])
            self.assertEqual([file.stem for file in (worker / "requalifications").glob("*.json")],
                             [first[0]["request"]])


if __name__ == "__main__":
    unittest.main()
