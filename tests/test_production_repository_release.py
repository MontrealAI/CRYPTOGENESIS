"""Exercise the repository publisher without creating a GitHub release or tag."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import call, patch

from cryptogenesis import codec
from qualification import production_repository_release as publisher
from qualification.repository_release_identity import LEGACY_IDENTITY, RepositoryReleaseIdentity, SUCCESSOR_TITLE


SOURCE = "a" * 40
TREE = "b" * 40
DIGEST = "c" * 64


class RepositoryPublisherTests(TestCase):
    def setUp(self):
        auth = {
            "GITHUB_EVENT_NAME": "workflow_dispatch",
            "GITHUB_RUN_ID": "31",
            "GITHUB_WORKFLOW_REF": publisher.WORKFLOW_REF,
            "GITHUB_WORKFLOW_SHA": SOURCE,
            "SOVEREIGN_REPOSITORY_SOFTWARE_SOURCE": SOURCE,
            "SOVEREIGN_REPOSITORY_SOFTWARE_MANIFEST_SHA256": DIGEST,
        }
        self.enterContext(patch.dict(publisher.os.environ, auth, clear=True))
        self.directory = Path(self.enterContext(TemporaryDirectory()))
        self.runs = {"qualification": {"id": 5}}
        (self.directory / publisher.profile.RUNS).write_bytes(codec.canonical(self.runs))
        source = self.enterContext(patch.object(publisher.D, "canonical_release_source", return_value=SOURCE))
        self.source = source
        self.enterContext(patch.object(publisher.D, "git", return_value=TREE))
        self.api = self.enterContext(patch.object(publisher.D, "api", side_effect=self._api))
        self.enterContext(patch.object(publisher.founding_bootstrap, "require_repository_admission_profile",
                                      create=True, return_value=publisher.profile.SCHEMA))
        self.verify = self.enterContext(patch.object(publisher.profile, "verify_directory"))
        self.gate = self.enterContext(patch.object(publisher.D, "gate", return_value=self.runs))
        self.transport = self.enterContext(patch.object(publisher.D, "publish_verified_files",
                                                       side_effect=self._transport))
        self.actor = 1
        self.reviewer = 3
        self.review_environment = 13
        self.prevent_self_review = True
        self.identity = LEGACY_IDENTITY
        self.branch_policy = []
        self.admin_bypass = False

    def _api(self, endpoint, **kwargs):
        if endpoint == f"environments/{publisher.ENVIRONMENT}":
            return {"name": publisher.ENVIRONMENT, "id": 13, "can_admins_bypass": self.admin_bypass,
                    "deployment_branch_policy": {"protected_branches": False, "custom_branch_policies": True},
                    "protection_rules": [
                {"type": "required_reviewers", "prevent_self_review": self.prevent_self_review,
                 "reviewers": [{"type": "User", "reviewer": {"id": 3}}]},
            ]}
        if endpoint == f"environments/{publisher.ENVIRONMENT}/deployment-branch-policies?per_page=100":
            self.assertTrue(kwargs["pages"])
            return [{"branch_policies": self.branch_policy}]
        if endpoint == "actions/runs/31":
            repository = {"full_name": publisher.D.REPO}
            return {"id": 31, "event": "workflow_dispatch", "head_sha": SOURCE, "head_branch": self.identity.branch,
                    "path": ".github/workflows/production-repository-release.yml",
                    "repository": repository, "head_repository": repository,
                    "actor": {"id": self.actor}, "triggering_actor": {"id": 2}}
        if endpoint == "actions/runs/31/approvals":
            return [{"state": "approved", "user": {"id": self.reviewer},
                     "environments": [{"id": self.review_environment, "name": publisher.ENVIRONMENT}]}]
        raise AssertionError((endpoint, kwargs))

    def _transport(self, files, source, selected_id, **options):
        self.assertEqual(set(files), publisher.profile.expected_products(SOURCE, identity=self.identity).keys()
                         | publisher.profile.CONTROLS)
        self.assertEqual(source, SOURCE)
        self.assertEqual(selected_id, 19)
        self.assertEqual(options["tag"], self.identity.tag)
        self.assertEqual(options["title"], self.identity.title)
        self.assertFalse(options["prerelease"])
        self.assertEqual(options["recheck_source"](), SOURCE)
        self.assertIn(DIGEST, options["notes"])
        self.assertIn(TREE, options["notes"])
        if not self.identity.legacy:
            self.assertTrue(options["notes"].startswith(f"**{SUCCESSOR_TITLE}**\n\n"))
        with patch.object(publisher.profile, "verify_attestation") as verify:
            prior = self.directory / "retained-proof.json"
            options["verify_attestation"](prior)
            verify.assert_called_once_with(self.directory, SOURCE, prior, identity=self.identity)
        return {"id": 19}

    def test_assembly_uses_exact_browser_run_and_auditable_manifest_digest(self):
        candidate = self.directory / "candidate"
        with patch.object(publisher.profile, "assemble") as assemble, patch.object(
            publisher.D, "checksum", return_value=DIGEST,
        ) as checksum:
            self.assertEqual(publisher.assemble(candidate, SOURCE, 91), DIGEST)
            assemble.assert_called_once_with(candidate, SOURCE, TREE, 91, identity=LEGACY_IDENTITY)
            checksum.assert_called_once_with(candidate / publisher.profile.MANIFEST)
            with self.assertRaisesRegex(ValueError, "positive integer"):
                publisher.assemble(candidate, SOURCE, 0)
            self.assertEqual(assemble.call_count, 1)
        self.transport.assert_not_called()

    def test_reuses_exact_inventory_transport_and_rechecks_before_promotion(self):
        with patch.object(publisher.profile, "recheck_successor", wraps=publisher.profile.recheck_successor) as recheck:
            self.assertEqual(publisher.publish(self.directory, SOURCE, DIGEST, 19), {"id": 19})
            recheck.assert_not_called()
        self.verify.assert_called_once_with(self.directory, SOURCE, TREE, DIGEST, identity=LEGACY_IDENTITY)
        self.assertEqual(self.gate.call_args_list, [call(SOURCE, successor=False)] * 2)

    def test_wrong_dispatch_workflow_ref_blocks_all_repository_reads(self):
        publisher.os.environ["GITHUB_WORKFLOW_REF"] = publisher.WORKFLOW_REF.replace("production-", "testnet-")
        with self.assertRaisesRegex(ValueError, "canonical repository software publisher"):
            publisher.publish(self.directory, SOURCE, DIGEST)
        self.source.assert_not_called()
        self.api.assert_not_called()
        self.transport.assert_not_called()

    def test_absent_genesis_integration_blocks_release(self):
        with patch.object(publisher.founding_bootstrap, "require_repository_admission_profile", None):
            with self.assertRaisesRegex(ValueError, "protected Genesis admission profile"):
                publisher.publish(self.directory, SOURCE, DIGEST)
        self.api.assert_not_called()
        self.transport.assert_not_called()

    def test_missing_independent_protection_blocks_release(self):
        self.prevent_self_review = False
        with self.assertRaisesRegex(ValueError, "enrolled independent protection"):
            publisher.publish(self.directory, SOURCE, DIGEST)
        self.transport.assert_not_called()

    def test_mismatched_source_or_manifest_approval_blocks_release(self):
        for key in ("SOVEREIGN_REPOSITORY_SOFTWARE_SOURCE", "SOVEREIGN_REPOSITORY_SOFTWARE_MANIFEST_SHA256"):
            with self.subTest(variable=key), patch.dict(publisher.os.environ, {key: "wrong"}):
                with self.assertRaisesRegex(ValueError, "protected environment did not approve"):
                    publisher.publish(self.directory, SOURCE, DIGEST)
        self.transport.assert_not_called()

    def test_only_a_separately_approved_matching_environment_can_publish(self):
        for reviewer, environment in ((1, 13), (2, 13), (3, 14)):
            self.reviewer = reviewer
            self.review_environment = environment
            with self.subTest(reviewer=reviewer, environment=environment):
                with self.assertRaisesRegex(ValueError, "lacks an independent enrolled publication approval"):
                    publisher.publish(self.directory, SOURCE, DIGEST)
        self.transport.assert_not_called()

    def test_invalid_candidate_or_changed_live_qualification_blocks_release(self):
        self.verify.side_effect = ValueError("attestation did not match the approved manifest")
        with self.assertRaisesRegex(ValueError, "attestation"):
            publisher.publish(self.directory, SOURCE, DIGEST)
        self.verify.side_effect = None
        self.gate.return_value = {"qualification": {"id": 6}}
        with self.assertRaisesRegex(ValueError, "canonical qualification changed"):
            publisher.publish(self.directory, SOURCE, DIGEST)
        self.transport.assert_not_called()

    def select_fixture_successor(self):
        self.identity = RepositoryReleaseIdentity("sovereign-v8.17.23")
        publisher.os.environ["GITHUB_WORKFLOW_REF"] = publisher.profile.WORKFLOW + "@refs/heads/" + self.identity.branch
        publisher.os.environ["SOVEREIGN_REPOSITORY_SOFTWARE_TAG"] = self.identity.tag
        self.branch_policy = [{"type": "branch", "name": self.identity.branch}]
        return self.identity

    def quorum_inputs(self):
        quorum = publisher.repository_release_quorum
        self.enterContext(patch.object(quorum, "expected", return_value={"fixture": True}))
        self.enterContext(patch.object(quorum, "read_approved", return_value=b"fixture quorum"))
        self.enterContext(patch.object(quorum, "verify", return_value=((20, 30), {"fixture": True})))
        self.enterContext(patch.object(publisher.legacy, "time", return_value=25))
        return {"quorum_url": "https://staging.example/quorum.json", "quorum_sha256": "d" * 64,
                "quorum_receipt": self.directory / "quorum.json"}

    def test_successor_routes_through_exact_same_protected_publisher(self):
        identity = self.select_fixture_successor()
        with patch.object(publisher.profile, "recheck_successor") as recheck:
            self.assertEqual(publisher.publish(self.directory, SOURCE, DIGEST, 19,
                                               identity=identity, **self.quorum_inputs()), {"id": 19})
            self.assertEqual(recheck.call_args_list, [call(self.directory, SOURCE, TREE, identity=identity)] * 2)
        self.verify.assert_called_once_with(self.directory, SOURCE, TREE, DIGEST, identity=identity)
        self.source.assert_called_with(identity.tag, SOURCE)
        self.assertEqual(self.gate.call_args_list, [call(SOURCE, successor=True)] * 2)

    def test_successor_without_quorum_is_refused_before_transfer(self):
        identity = self.select_fixture_successor()
        with self.assertRaisesRegex(ValueError, "enrolled release quorum"):
            publisher.publish(self.directory, SOURCE, DIGEST, 19, identity=identity)
        self.transport.assert_not_called()

    def test_successor_missing_supplemental_evidence_prevents_transfer(self):
        identity = self.select_fixture_successor()
        with patch.object(publisher.profile, "recheck_successor", side_effect=ValueError("missing supplemental run")):
            with self.assertRaisesRegex(ValueError, "missing supplemental run"):
                publisher.publish(self.directory, SOURCE, DIGEST, 19, identity=identity, **self.quorum_inputs())
        self.transport.assert_not_called()

    def test_successor_supplemental_drift_prevents_final_promotion(self):
        identity = self.select_fixture_successor()
        with patch.object(publisher.profile, "recheck_successor",
                          side_effect=[None, ValueError("supplemental run changed")]) as recheck:
            with self.assertRaisesRegex(ValueError, "supplemental run changed"):
                publisher.publish(self.directory, SOURCE, DIGEST, 19, identity=identity, **self.quorum_inputs())
            self.assertEqual(recheck.call_args_list, [call(self.directory, SOURCE, TREE, identity=identity)] * 2)
        self.transport.assert_called_once()

    def test_wrong_branch_wildcard_tag_rule_and_admin_bypass_are_refused(self):
        identity = self.select_fixture_successor()
        for wrong in [{"type": "branch", "name": "release/*"}, {"type": "tag", "name": identity.branch},
                      {"type": "branch", "name": LEGACY_IDENTITY.branch}]:
            with self.subTest(wrong=wrong):
                self.branch_policy = [wrong]
                with self.assertRaisesRegex(ValueError, "exact protected environment enrollment"):
                    publisher.publish(self.directory, SOURCE, DIGEST, identity=identity)
        self.branch_policy = [{"type": "branch", "name": identity.branch}]
        self.admin_bypass = True
        with self.assertRaisesRegex(ValueError, "protected environment with exact branch enrollment"):
            publisher.publish(self.directory, SOURCE, DIGEST, identity=identity)
        self.transport.assert_not_called()

    def test_cross_version_dispatch_and_protected_tag_pin_are_refused(self):
        identity = self.select_fixture_successor()
        with patch.dict(publisher.os.environ, {"GITHUB_WORKFLOW_REF": publisher.WORKFLOW_REF}):
            with self.assertRaisesRegex(ValueError, "canonical repository software publisher"):
                publisher.publish(self.directory, SOURCE, DIGEST, identity=identity)
        with patch.dict(publisher.os.environ, {"SOVEREIGN_REPOSITORY_SOFTWARE_TAG": LEGACY_IDENTITY.tag}):
            with self.assertRaisesRegex(ValueError, "exact repository software tag"):
                publisher.publish(self.directory, SOURCE, DIGEST, identity=identity)
        self.transport.assert_not_called()
