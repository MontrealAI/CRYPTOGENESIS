"""Fault-oriented publisher tests use an in-memory GitHub REST fixture, never a live token."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from qualification import testnet_prerelease as release


REAL_UPLOAD = release.upload_asset


class ReleaseAPI:
    def __init__(self, sha):
        self.sha = sha
        self.tag = release.TAG
        self.created = None
        self.ref = None
        self.assets = {}
        self.direct = False
        self.listed = []
        self.calls = []
        self.immutable = True

    def __call__(self, path, *, method="GET", fields=(), **kw):
        self.calls.append((path, method))
        data = dict(fields)
        if path == "releases/tags/" + self.tag:
            return self.created if self.direct else None
        if path == "releases?per_page=100":
            return [self.listed]
        if path == "git/ref/tags/" + self.tag:
            return self.ref
        if path == "git/refs" and method == "POST":
            assert data["ref"] == "refs/tags/" + self.tag
            self.ref = {"object":{"sha":data["sha"], "type":"commit"}}
            return self.ref
        if path == "releases" and method == "POST":
            assert self.created is None
            self.created = dict(data, id=37, draft=True, prerelease=data["prerelease"] == "true",
                                html_url=f"https://github.com/{release.REPO}/releases/tag/{self.tag}")
            return self.created.copy()
        if path == "releases/37/assets?per_page=100":
            return [list(self.assets.values())]
        if path == "releases/37":
            if method == "PATCH":
                self.created.update(draft=False, immutable=self.immutable)
            return self.created.copy()
        if path == "releases/99":
            return None
        raise AssertionError((path,method))

    def upload(self, identifier, name, path, digest):
        assert identifier == 37 and self.created["draft"] and name not in self.assets
        self.assets[name] = {"id":100 + len(self.assets),"name":name,"digest":digest,"size":path.stat().st_size,"state":"uploaded"}


class NumericReleasePublisher(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        base = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.output = base/"assets"
        self.output.mkdir()
        (self.output/"SHA256SUMS").write_bytes(b"subject")
        self.bundle = base/"proof"
        self.bundle.write_bytes(b"first proof")
        self.summary = base/"summary"
        self.sha = "a"*40
        self.server = ReleaseAPI(self.sha)
        self.proofs = []
        def attest(out, sha, bundle, *, tag):
            self.assertEqual((out, sha, tag), (self.output, self.sha, self.server.tag))
            self.proofs.append(bundle.read_bytes())
        for name,target in (("api",self.server),("upload_asset",self.server.upload),("check_attestation",attest),
                            ("canonical_source",lambda **kwargs:self.sha),
                            ("verify_directory",lambda *args, **kwargs:None),("sleep",lambda n:None)):
            self.stack.enter_context(patch.object(release,name,target))
        self.immutability_preflight = self.stack.enter_context(patch.object(
            release, "require_immutable_releases",
            side_effect=lambda: self.server.calls.append(("immutable-releases", "GET")),
        ))
        self.stack.enter_context(patch.dict(os.environ, GITHUB_STEP_SUMMARY=str(self.summary)))

    def publish(self, selected=None):
        release.publish(self.output, self.sha, {}, self.bundle, selected, tag=self.server.tag,
                        approved_source=self.sha if self.server.tag != release.TAG else "")

    def test_creation_id_is_retained_when_list_and_tag_discovery_omit_draft(self):
        self.publish()
        self.assertIn("37",self.summary.read_text())
        self.assertTrue(self.server.created["immutable"])
        self.assertEqual(self.server.calls.count(("releases","POST")),1)
        checks = [i for i, call in enumerate(self.server.calls) if call == ("immutable-releases", "GET")]
        self.assertEqual(len(checks), 2)
        self.assertLess(checks[0], self.server.calls.index(("releases", "POST")))
        self.assertLess(checks[1], self.server.calls.index(("releases/37", "PATCH")))
        self.assertLess(self.server.calls.index(("releases/37","GET")), self.server.calls.index(("git/refs","POST")))
        self.assertTrue({"SHA256SUMS","SHA256SUMS.sigstore.json"} == self.server.assets.keys())
        self.assertTrue(("releases/37","GET") in self.server.calls)

    def test_retry_by_id_recovers_after_creation_and_verifies_old_attestation_by_asset_id(self):
        with patch.object(release,"upload_asset",side_effect=OSError("interrupted transfer")), self.assertRaises(OSError):
            self.publish()
        self.assertIn("37",self.summary.read_text())
        self.assertTrue(self.server.created["draft"])
        proof_name = "SHA256SUMS.sigstore.json"
        self.server.upload(37,proof_name,self.bundle,release.digest_value(self.bundle))
        self.bundle.write_bytes(b"new valid proof")
        asset_id = self.server.assets[proof_name]["id"]
        def download(*args,stdout):
            self.assertEqual(args,("api","-H","Accept: application/octet-stream",f"repos/{release.REPO}/releases/assets/{asset_id}"))
            stdout.write(b"first proof")
        with patch.object(release,"gh",download):
            self.publish(selected=37)
            self.server.direct = True
            self.publish()
        self.assertIn(b"first proof",self.proofs)
        self.assertEqual(self.server.calls.count(("releases","POST")),1)
        self.assertEqual(self.server.calls.count(("releases/37","PATCH")),1)

    def test_metadata_and_collision_checks_precede_any_resume_upload(self):
        with patch.object(release,"upload_asset",side_effect=OSError()), self.assertRaises(OSError):
            self.publish()
        original = self.server.created.copy()
        for change in ({"body":"different"},{"target_commitish":"b"*40},{"prerelease":False},{"tag_name":"another"},{"id":99}):
            self.server.created = original | change
            with self.subTest(change=change),self.assertRaises(ValueError):
                self.publish(selected=37)
        self.server.created = original
        self.server.listed=[original|{"id":42}]
        with self.assertRaisesRegex(ValueError,"conflicting release IDs"):
            self.publish(selected=37)
        self.assertEqual(self.server.assets,{})
        self.server.listed=[]
        with self.assertRaisesRegex(ValueError,"recorded release ID"):
            self.publish()

    def test_mutable_or_mismatched_published_assets_refused(self):
        self.server.immutable = False
        with self.assertRaisesRegex(ValueError,"mutable"):
            self.publish()
        self.server.created["immutable"] = True
        self.server.created["draft"] = False
        self.server.direct = True
        self.server.assets["SHA256SUMS"]["digest"]="sha256:"+("0"*64)
        with self.assertRaisesRegex(ValueError,"differing existing"):
            self.publish()

    def test_immutability_revoked_after_draft_keeps_the_release_private(self):
        self.immutability_preflight.side_effect = [None, ValueError("immutability disabled")]
        with self.assertRaisesRegex(ValueError, "immutability disabled"):
            self.publish()
        self.assertTrue(self.server.created["draft"])
        self.assertNotIn(("releases/37", "PATCH"), self.server.calls)

    def test_successor_resume_rejects_a_historical_draft_id(self):
        self.server.tag = "sovereign-testnet-v0.1.0-rc.24"
        with patch.object(release, "upload_asset", side_effect=OSError("interrupted transfer")):
            with self.assertRaises(OSError):
                self.publish()
        self.assertIn(self.server.tag, self.summary.read_text())
        self.assertEqual(self.server.created["tag_name"], self.server.tag)
        original = self.server.created.copy()
        self.server.created["tag_name"] = release.TAG
        with self.assertRaisesRegex(ValueError, "release ID, tag, source"):
            self.publish(selected=37)
        self.assertEqual(self.server.assets, {})
        self.server.created = original
        self.publish(selected=37)
        self.assertTrue(self.server.created["immutable"])
        self.assertEqual(self.server.calls.count(("releases", "POST")), 1)


    def test_upload_uses_numeric_fixed_host_and_verifies_acknowledgement(self):
        path = self.output / "SHA256SUMS"
        digest = release.digest_value(path)
        transport = MagicMock()
        response = transport.getresponse.return_value
        response.status = 201
        ack = {"id":201, "name":path.name, "digest":digest, "size":path.stat().st_size, "state":"uploaded"}
        response.read.return_value = json.dumps(ack).encode()
        with patch.object(release.http.client, "HTTPSConnection", return_value=transport) as connect, patch.dict(os.environ, GH_TOKEN="offline-fixture"):
            REAL_UPLOAD(37, path.name, path, digest)
            connect.assert_called_once_with("uploads.github.com", timeout=120)
            method, endpoint = transport.request.call_args.args
            self.assertEqual(method,"POST")
            self.assertEqual(endpoint, "/repos/MontrealAI/CRYPTOGENESIS/releases/37/assets?name=SHA256SUMS")
            self.assertEqual(transport.request.call_args.kwargs["headers"]["Content-Length"],str(len(b"subject")))
            response.read.return_value = json.dumps(ack|{"digest":"other"}).encode()
            with self.assertRaisesRegex(ValueError,"acknowledgement"):
                REAL_UPLOAD(37,path.name,path,digest)
            response.status = 307
            with self.assertRaisesRegex(ValueError,"307"):
                REAL_UPLOAD(37,path.name,path,digest)
