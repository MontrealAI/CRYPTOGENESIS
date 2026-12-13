import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import check_public_release as check


class PublicReleaseReadbackTests(unittest.TestCase):
    def setUp(self):
        self.frozen_tag = "sovereign-v1.0.0"
        self.state = {"founding_software": {"tag": self.frozen_tag}}
        self.legacy = self.release(self.frozen_tag, 17, "a" * 40, "2026-12-10T01:00:00Z")
        self.prerelease = {**self.release("sovereign-testnet-v0.1.0-rc.14", 18, "b" * 40, "2026-12-10T02:00:00Z"),
                           "prerelease": True}
        self.pin = {"tag": "sovereign-v1.1.0", "release_id": 19, "source": "c" * 40,
                    "tree": "d" * 40, "manifest_sha256": "e" * 64}
        self.successor = self.release(self.pin["tag"], 19, self.pin["source"], "2026-12-11T00:00:00Z")
        self.catalog = [self.prerelease, self.successor, self.legacy]
        self.receipt = {"repository": "MontrealAI/CRYPTOGENESIS", "tag": self.pin["tag"], "id": 19,
                        "source": self.pin["source"], "tree": self.pin["tree"], "manifest_sha256": self.pin["manifest_sha256"],
                        "published_at": self.successor["published_at"], "attestation_verified": True,
                        "immutable_release_verified": True, "scope": "software-distribution-only",
                        "financial_admission": False, "financial_activation": False}

    @staticmethod
    def release(tag, release_id, source, timestamp):
        return {"tag_name": tag, "id": release_id, "target_commitish": source, "published_at": timestamp,
                "immutable": True, "draft": False, "prerelease": False}

    def api(self, path):
        if path == check.RELEASE_LIST:
            return self.catalog
        if path == check.LATEST_RELEASE:
            return next(row for row in self.catalog if not row["prerelease"])
        if path == "/git/commits/" + self.pin["source"]:
            return {"sha": self.pin["source"], "tree": {"sha": self.pin["tree"]}}
        return "unchanged legacy metadata"

    def test_legacy_only_uses_unmodified_live_checks(self):
        self.catalog.remove(self.successor)
        read_api = self.api
        with (patch.object(check.gateway, "api_json", read_api),
              patch.object(check.gateway, "check_live") as frozen,
              patch.object(check.repository_distribution, "fetch_published") as authenticate):
            self.assertIsNone(check.check_live(self.state, {}, None))
            frozen.assert_called_once_with(self.state, {})
            authenticate.assert_not_called()
            self.assertIs(check.gateway.api_json, read_api)

    def test_successor_authenticates_before_scoping_catalog_to_frozen_edition(self):
        def verify_frozen(state, test_release):
            authenticate.assert_called_once()
            self.assertEqual(state, self.state)
            self.assertEqual(test_release, {})
            self.assertEqual(check.gateway.api_json(check.RELEASE_LIST), [self.prerelease, self.legacy])
            self.assertEqual(check.gateway.api_json("/legacy-detail"), "unchanged legacy metadata")

        read_api = self.api
        with (patch.object(check.gateway, "api_json", read_api),
              patch.object(check.gateway, "check_live", side_effect=verify_frozen) as frozen,
              patch.object(check.repository_distribution, "fetch_published", return_value=self.receipt) as authenticate):
            self.assertEqual(check.check_live(self.state, {}, json.dumps(self.pin)), self.receipt)
            frozen.assert_called_once()
            self.assertEqual(authenticate.call_args.args[:4],
                             (self.pin["source"], self.pin["tree"], self.pin["manifest_sha256"], 19))
            self.assertEqual(authenticate.call_args.kwargs["identity"].tag, self.pin["tag"])
            self.assertIs(check.gateway.api_json, read_api)

    def test_unknown_latest_ambiguous_catalog_and_wrong_pin_fail_closed(self):
        cases = [
            (None, self.catalog, "independent software pin"),
            (json.dumps({**self.pin, "source": self.legacy["target_commitish"]}), self.catalog, "differs from the independent pin"),
            (json.dumps(self.pin), [*self.catalog, self.release("sovereign-v1.2.0", 20, "f" * 40, "2026-12-11T01:00:00Z")],
             "multiple stable successors"),
        ]
        for pin_input, catalog, error in cases:
            with (self.subTest(error=error),
                  patch.object(self, "catalog", catalog),
                  patch.object(check.gateway, "api_json", self.api),
                  patch.object(check.gateway, "check_live") as frozen,
                  patch.object(check.repository_distribution, "fetch_published") as authenticate):
                with self.assertRaisesRegex(ValueError, error):
                    check.check_live(self.state, {}, pin_input)
                frozen.assert_not_called()
                authenticate.assert_not_called()

    def test_latest_endpoint_must_agree_with_the_catalog(self):
        with (patch.object(check.gateway, "api_json", side_effect=[self.catalog, self.legacy]),
              patch.object(check.repository_distribution, "fetch_published") as authenticate):
            with self.assertRaisesRegex(ValueError, "latest release differs"):
                check.check_live(self.state, {}, json.dumps(self.pin))
            authenticate.assert_not_called()

    def test_metadata_cannot_substitute_for_successful_signed_readback(self):
        refused = {**self.receipt, "attestation_verified": False}
        with (patch.object(check.gateway, "api_json", self.api),
              patch.object(check.gateway, "check_live") as frozen,
              patch.object(check.repository_distribution, "fetch_published", return_value=refused)):
            with self.assertRaisesRegex(ValueError, "signed successor readback"):
                check.check_live(self.state, {}, json.dumps(self.pin))
            frozen.assert_not_called()

    def test_notice_catalog_change_after_frozen_checks(self):
        def verify_frozen(*args):
            self.catalog = [self.prerelease, self.legacy]

        with (patch.object(check.gateway, "api_json", self.api),
              patch.object(check.gateway, "check_live", side_effect=verify_frozen),
              patch.object(check.repository_distribution, "fetch_published", return_value=self.receipt)):
            with self.assertRaisesRegex(ValueError, "catalog changed"):
                check.check_live(self.state, {}, json.dumps(self.pin))

class V333PublicReleaseReadbackTests(PublicReleaseReadbackTests):
    """Synthetic catalog controls only; never assert actual publication."""

    def setUp(self):
        super().setUp()
        self.pin["tag"] = "sovereign-v3.3.3"
        self.successor["tag_name"] = self.pin["tag"]
        self.receipt["tag"] = self.pin["tag"]

    def test_previous_version_pin_cannot_admit_v333(self):
        old_pin = {**self.pin, "tag": "sovereign-v1.1.0"}
        with (patch.object(check.gateway, "api_json", self.api),
              patch.object(check.gateway, "check_live") as frozen,
              patch.object(check.repository_distribution, "fetch_published") as authenticate):
            with self.assertRaises(ValueError):
                check.check_live(self.state, {}, json.dumps(old_pin))
            frozen.assert_not_called()
            authenticate.assert_not_called()
