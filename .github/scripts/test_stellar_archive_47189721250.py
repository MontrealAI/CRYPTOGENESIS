"""Bounded offline tests of the actual checkout-free publisher and read-only collector."""
from copy import deepcopy
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from textwrap import dedent
import unittest
from unittest.mock import patch
from zipfile import ZipFile


HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("collector", HERE / "stellar_archive_47189721250.py")
collector = importlib.util.module_from_spec(spec)
spec.loader.exec_module(collector)


def writer():
    doc = (HERE.parent / "workflows/stellar-state-evidence-47189721250.yml").read_text()
    block = doc.split("          python3 -I - <<'PY'\n", 1)[1].rsplit("          PY\n", 1)[0]
    state = {"__name__": "archival_publisher_under_test"}
    exec(compile(dedent(block), "checkout-free-publisher", "exec"), state)
    return state


def digest(value):
    return hashlib.sha256(value).hexdigest()


class MockRegistry:
    """Only the narrow methods this single immutable evidence edition is authorized to call."""
    def __init__(self, g):
        self.g = g
        self.original = {"actions/artifacts/37/zip": b"original public archive",
                         "contents/" + g["SOURCE_PATH"] + "/README-EN.md?ref=reviewed": b"bilingual evidence"}
        self.files = {"head.zip": (23, digest(b"original public archive"), 37),
                      "README-EN.md": (18, digest(b"bilingual evidence"), None)}
        self.tag = None
        self.release = None
        self.other = {"id": 409, "tag_name": "sovereign-testnet-separate"}
        self.members, self.bytes, self.writes = {}, {}, []
        self.reads = []
        self.source_expired = False
        g.update(gh=self.gh, upload=self.upload, FILES=self.files)

    def gh(self, endpoint, *, method="GET", payload=None, missing=False, stream=None, accept=None):
        self.reads.append((method, endpoint))
        if method == "GET":
            if endpoint == "git/ref/tags/" + self.g["TAG"]:
                return self.tag
            if endpoint.startswith("releases?per_page="):
                return [self.other, *([self.release] if self.release else [])]
            if endpoint == "releases/latest":
                return self.other
            if endpoint in ("releases/tags/" + self.g["TAG"], "releases/12"):
                return self.release
            if endpoint == "releases/12/assets?per_page=100":
                return list(self.members.values())
            if endpoint.startswith("releases/assets/"):
                assert accept == "application/octet-stream"
                stream.write(self.bytes[int(endpoint.rsplit("/", 1)[1])])
                return
            if endpoint in self.original:
                assert accept == ("application/vnd.github+json" if endpoint.startswith("actions/artifacts/")
                                  else "application/vnd.github.raw+json")
                if self.source_expired:
                    raise ValueError("original source expired")
                stream.write(self.original[endpoint])
                return
        if method == "POST" and endpoint == "releases" and self.release is None and self.tag is None:
            assert payload["target_commitish"] == self.g["TARGET"] and payload["draft"] and payload["prerelease"] and payload["make_latest"] == "false"
            self.writes.append(("create", 12))
            self.release = {**payload, "id": 12, "author": {"login": "github-actions[bot]", "id": 41898282}}
            return self.release
        if method == "PATCH" and endpoint == "releases/12" and self.release["draft"]:
            assert payload == {"draft": False, "prerelease": True, "make_latest": "false"}
            self.writes.append(("publish", 12))
            self.release.update(payload)
            self.tag = {"ref": "refs/tags/" + self.g["TAG"], "object": {"type": "commit", "sha": self.g["TARGET"]}}
            return self.release
        raise AssertionError(f"unexpected external operation {method} {endpoint}")

    def upload(self, rid, name, path):
        assert rid == 12 and self.release["draft"] and name not in self.members
        data = path.read_bytes()
        number = len(self.members) + 100
        self.bytes[number] = data
        self.members[name] = {"id": number, "state": "uploaded", "size": len(data), "name": name,
                              "digest": "sha256:" + digest(data), "browser_download_url": "https://example.invalid/" + name}
        self.writes.append(("upload", name))


class Publisher(unittest.TestCase):
    def setUp(self):
        self.w = writer()
        self.repo = MockRegistry(self.w)
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        env = patch.dict(os.environ, GITHUB_SHA="reviewed")
        env.start()
        self.addCleanup(env.stop)

    def run_archive(self):
        return self.w["publish"](self.directory.name)

    def test_actual_upload_transport_streams_fixed_size_to_the_selected_release_id(self):
        from unittest.mock import MagicMock
        w = writer()
        w["FILES"] = self.repo.files
        path = Path(self.directory.name) / "head.zip"
        path.write_bytes(b"original public archive")
        connection = MagicMock()
        response = connection.getresponse.return_value
        response.status = 201
        response.read.return_value = json.dumps({"name": "head.zip", "size": 23, "state": "uploaded",
                                           "digest": "sha256:" + digest(path.read_bytes())}).encode()
        def check(method, url, body, headers):
            self.assertEqual(method, "POST")
            self.assertEqual(url, "/repos/MontrealAI/CRYPTOGENESIS/releases/12/assets?name=head.zip")
            self.assertEqual(headers["Content-Length"], "23")
            self.assertEqual(headers["Authorization"], "Bearer disposable-fixture")
            self.assertEqual(body.read(), path.read_bytes())
        connection.request.side_effect = check
        with patch.dict(os.environ, GH_TOKEN="disposable-fixture"), patch.object(
                w["http"].client, "HTTPSConnection", return_value=connection) as factory:
            w["upload"](12, "head.zip", path)
            factory.assert_called_once_with("uploads.github.com", timeout=600)
        connection.close.assert_called_once()

    def test_draft_exact_bytes_publish_and_idempotent_expired_source(self):
        result = self.run_archive()
        self.assertEqual(result["target"], self.w["TARGET"])
        self.assertEqual(self.repo.writes, [("create", 12), ("upload", "README-EN.md"), ("upload", "head.zip"), ("publish", 12)])
        self.repo.writes.clear()
        self.repo.source_expired = True
        self.assertEqual(self.run_archive(), result)
        self.assertEqual(self.repo.writes, [])
        self.assertEqual(self.repo.other, {"id": 409, "tag_name": "sovereign-testnet-separate"})

    def test_interrupted_draft_resumes_only_missing_bytes(self):
        original = self.repo.upload
        def stop(rid, name, path):
            if name == "head.zip":
                raise ValueError("operator interruption")
            original(rid, name, path)
        self.w["upload"] = stop
        with self.assertRaisesRegex(ValueError, "interruption"):
            self.run_archive()
        self.assertTrue(self.repo.release["draft"])
        self.repo.writes.clear()
        self.w["upload"] = original
        self.run_archive()
        self.assertEqual(self.repo.writes, [("upload", "head.zip"), ("publish", 12)])

    def test_foreign_or_preexisting_bare_tag_never_changes(self):
        for sha, error in (("0" * 40, "conflicting"), (self.w["TARGET"], "bare tag")):
            self.repo.tag = {"ref": "refs/tags/" + self.w["TAG"], "object": {"type": "commit", "sha": sha}}
            with self.assertRaisesRegex(ValueError, error):
                self.run_archive()
            self.assertEqual(self.repo.writes, [])

    def test_conflicting_draft_asset_metadata_or_underlying_bytes_refused_without_mutation(self):
        self.run_archive()
        self.repo.release["draft"] = True
        self.repo.writes.clear()
        name = "head.zip"
        self.repo.bytes[self.repo.members[name]["id"]] = b"wrong"
        with self.assertRaisesRegex(ValueError, "wrong delivered size"):
            self.run_archive()
        self.repo.members[name]["digest"] = "sha256:" + "0" * 64
        with self.assertRaisesRegex(ValueError, "conflicting existing asset"):
            self.run_archive()
        self.assertFalse(self.repo.writes)

    def test_existing_foreign_release_or_extra_asset_refused(self):
        self.run_archive()
        self.repo.writes.clear()
        self.repo.release["body"] = "different release"
        with self.assertRaisesRegex(ValueError, "conflicts"):
            self.run_archive()
        self.repo.release["body"] = self.w["BODY"]
        self.repo.members["unrelated"] = {"name": "unrelated"}
        with self.assertRaisesRegex(ValueError, "unexpected"):
            self.run_archive()
        self.assertFalse(self.repo.writes)

    def test_incomplete_published_release_is_never_repaired(self):
        self.run_archive()
        self.repo.writes.clear()
        del self.repo.members["head.zip"]
        with self.assertRaisesRegex(ValueError, "published asset roster"):
            self.run_archive()
        self.assertFalse(self.repo.writes)


class Transport(unittest.TestCase):
    def setUp(self):
        import urllib.error
        from io import BytesIO
        from email.message import Message
        from unittest.mock import MagicMock
        self.http = collector._http
        self.response = lambda body: BytesIO(body)
        def problem(code, headers=None, message=b'{}', host="api.github.com"):
            hdr = Message()
            for key, value in (headers or {}).items():
                hdr[key] = value
            return urllib.error.HTTPError("https://" + host + "/original", code, "fixture", hdr, BytesIO(message))
        self.error = problem
        self.opener = MagicMock()
        mock = patch.object(self.http.urllib.request, "build_opener", return_value=self.opener)
        mock.start()
        self.addCleanup(mock.stop)
        wait = patch.object(self.http.time, "sleep")
        self.sleep = wait.start()
        self.addCleanup(wait.stop)

    def call(self, **options):
        return self.http.request_github("MontrealAI/CRYPTOGENESIS", "releases/tags/fixture", **options)

    def test_both_collectors_use_same_reviewed_status_transport(self):
        source = (HERE / "stellar_archive_http.py").read_text()
        section = source[source.index("import http.client"):].rstrip()
        doc = (HERE.parent / "workflows/stellar-state-evidence-47189721250.yml").read_text()
        block = dedent(doc.split("          python3 -I - <<'PY'\n")[1].rsplit("          PY\n", 1)[0])
        self.assertEqual(block.count(section), 1)

    def test_http_status_404_is_absence_only_for_original_api(self):
        self.opener.open.side_effect = [self.error(404, message=b'{"message":"custom wording"}'),
                                       self.error(404, host="release-assets.githubusercontent.com")]
        self.assertIsNone(self.call(missing=True))
        with self.assertRaisesRegex(ValueError, "HTTP 404"):
            self.call(missing=True)
        self.sleep.assert_not_called()

    def test_regular_forbidden_and_unauthorized_never_become_absent_or_leak_body(self):
        self.opener.open.side_effect = [self.error(403, {"X-GitHub-Request-Id": "ABC:123"},
                                                  b'{"message":"sensitive fixture output"}'), self.error(401)]
        with self.assertRaisesRegex(ValueError, r"HTTP 403 x-github-request-id=ABC:123$") as trapped:
            self.call(missing=True)
        self.assertNotIn("sensitive", str(trapped.exception))
        with self.assertRaisesRegex(ValueError, "HTTP 401"):
            self.call(missing=True)
        self.sleep.assert_not_called()

    def test_rate_limits_use_retry_after_reset_and_secondary_default(self):
        for code, headers, msg, expected in ((429, {"Retry-After": "9"}, b"{}", 9),
                (403, {"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "107"}, b"{}", 8),
                (403, {}, b'{"message":"secondary rate limit"}', 60)):
            with self.subTest(expected=expected):
                self.sleep.reset_mock()
                self.opener.open.side_effect = [self.error(code, headers, msg), self.response(b'{"id":7}')]
                with patch.object(self.http.time, "time", return_value=100):
                    self.assertEqual(self.call(missing=True), {"id":7})
                self.sleep.assert_called_once_with(expected)

    def test_rate_beyond_budget_and_ambiguous_write_stop_without_repeating(self):
        self.opener.open.side_effect = [self.error(429, {"Retry-After":"4000"}), self.error(503)]
        with self.assertRaisesRegex(ValueError, r"HTTP 429 retry-after=4000"):
            self.call()
        with patch.dict(os.environ, GH_TOKEN="test-only"), self.assertRaisesRegex(ValueError, "HTTP 503"):
            self.call(method="POST", payload={"test": True})
        self.sleep.assert_not_called()

    def test_original_archives_release_assets_and_raw_repository_contents_negotiate_separately(self):
        from io import BytesIO
        cases = (("actions/artifacts/15768926644/zip", "application/vnd.github+json"),
                 ("releases/assets/123", "application/octet-stream"),
                 ("contents/docs/evidence/README-EN.md?ref=reviewed", "application/vnd.github.raw+json"))
        for endpoint, expected in cases:
            with self.subTest(endpoint=endpoint):
                self.assertEqual(self.http.download_media(endpoint), expected)
                self.opener.open.side_effect = [self.response(b"receipt bytes")]
                out = BytesIO()
                collector.gh(endpoint, output=out)
                self.assertEqual(out.getvalue(), b"receipt bytes")
                self.assertEqual(self.opener.open.call_args.args[0].get_header("Accept"), expected)
        with self.assertRaisesRegex(ValueError, "unrecognized"):
            self.http.download_media("actions/artifacts/123")

    def test_signed_redirect_get_does_not_forward_the_bearer(self):
        request = self.http.urllib.request.Request("https://api.github.com/repos/owner/repo/resource")
        request.add_unredirected_header("Authorization", "Bearer test-only")
        request.add_header("Accept", "application/vnd.github+json")
        request.add_header("X-GitHub-Api-Version", "2022-11-28")
        target = "https://release-assets.githubusercontent.com/synthetic-object"
        actual = self.http.GitHubRedirect().redirect_request(request, None, 302, "", {}, target)
        self.assertFalse(any(k.lower() in {"authorization", "x-github-api-version"} for k,_ in actual.header_items()))
        self.assertEqual(actual.get_header("Accept"), "*/*")
        with self.assertRaisesRegex(ValueError, "unexpected"):
            self.http.GitHubRedirect().redirect_request(request, None, 302, "", {}, "http://wrong.invalid/")

    def test_partial_binary_read_is_retried_into_an_empty_destination(self):
        from io import BytesIO
        class Broken(BytesIO):
            def read(self, size=-1):
                if self.tell():
                    raise ConnectionResetError()
                return super().read(3)
        self.opener.open.side_effect = [Broken(b"old-partial"), self.response(b"complete")]
        out = BytesIO()
        self.assertIsNone(self.call(stream=out, accept="application/octet-stream"))
        self.assertEqual(out.getvalue(), b"complete")
        self.sleep.assert_called_once_with(2)


class Collection(unittest.TestCase):
    def test_committed_manifest_and_writer_enrollment_match(self):
        t = collector.load_trace()
        files = writer()["FILES"]
        self.assertEqual(len(files), 8)
        for a in t["artifacts"]:
            self.assertEqual(files[a["name"] + ".zip"], (a["size_in_bytes"], a["digest"][7:], a["id"]))
        for n in ("README-EN.md", "README-FR.md", "TRACE.json", "SHA256SUMS"):
            b = (collector.DATA / n).read_bytes()
            self.assertEqual(files[n], (len(b), digest(b), None))

    def test_pre_expiry_collection_validates_original_roster_without_probing_future_release(self):
        from datetime import datetime, timezone
        t = collector.load_trace()
        run = {**t["run"], "repository": {"id": t["repository_id"]}, "head_repository": {"id": t["repository_id"]}}
        prefix = f"actions/runs/{collector.RUN}"
        frozen = {prefix + "/attempts/1": run, prefix + "/attempts/1/jobs?per_page=100": {"total_count": 2, "jobs": t["jobs"]},
                  prefix + "/artifacts?per_page=100": {"total_count": 4, "artifacts": t["artifacts"]}}
        seen = []
        class BeforeExpiry(datetime):
            @classmethod
            def now(cls, tz=None):
                return datetime(2026, 12, 3, tzinfo=timezone.utc)
        def answer(endpoint, **options):
            seen.append(endpoint)
            if endpoint in frozen:
                return frozen[endpoint]
            if endpoint.startswith("actions/artifacts/") and endpoint.endswith("/zip"):
                raise RuntimeError("reached original byte download")
            self.fail("unexpected metadata lookup " + endpoint)
        with TemporaryDirectory() as tmp, patch.object(collector, "gh", side_effect=answer), patch.object(
                collector, "datetime", BeforeExpiry), self.assertRaisesRegex(RuntimeError, "original byte"):
            collector.collect(Path(tmp) / "stage")
        self.assertEqual(seen[:3], [prefix + "/artifacts?per_page=100", prefix + "/attempts/1", prefix + "/attempts/1/jobs?per_page=100"])

    def test_original_job_and_artifact_disagreement_refused(self):
        t = collector.load_trace()
        run = {**t["run"], "repository": {"id": t["repository_id"]}, "head_repository": {"id": t["repository_id"]}}
        jobs = {"total_count": len(t["jobs"]), "jobs": deepcopy(t["jobs"])}
        artifacts = {"total_count": len(t["artifacts"]), "artifacts": deepcopy(t["artifacts"])}
        collector.identity(t, run, jobs, artifacts)
        jobs["jobs"][1]["conclusion"] = "failure"
        with self.assertRaisesRegex(ValueError, "original job"):
            collector.identity(t, run, jobs, artifacts)
        jobs["jobs"][1]["conclusion"] = "success"
        artifacts["artifacts"][0]["digest"] = "sha256:" + "0" * 64
        with self.assertRaisesRegex(ValueError, "artifact identity"):
            collector.identity(t, run, jobs, artifacts)

    def test_extra_or_duplicate_original_registry_member_is_rejected_before_detail_lookup(self):
        t = collector.load_trace()
        run = {**t["run"], "repository": {"id": t["repository_id"]}, "head_repository": {"id": t["repository_id"]}}
        jobs = {"total_count": len(t["jobs"]), "jobs": t["jobs"]}
        observed = deepcopy(t["artifacts"])
        extra = {**observed[0], "id": 999, "name": "unenrolled"}
        for count, rows in ((5, observed + [extra]), (5, observed), (4, [*observed[:3], observed[0]])):
            with self.subTest(count=count, observed=len(rows)):
                with self.assertRaisesRegex(ValueError, "original artifact roster differs"):
                    collector.identity(t, run, jobs, {"total_count": count, "artifacts": rows},
                                       lambda _: self.fail("lookup before complete roster validation"))

    def test_missing_nested_run_metadata_is_completed_only_from_consistent_enrolled_detail(self):
        t = collector.load_trace()
        run = {**t["run"], "repository": {"id": t["repository_id"]}, "head_repository": {"id": t["repository_id"]}}
        jobs = {"total_count": len(t["jobs"]), "jobs": t["jobs"]}
        rows = deepcopy(t["artifacts"])
        original = deepcopy(rows[0])
        del rows[0]["workflow_run"]
        registry = {"total_count": len(rows), "artifacts": rows}
        fetched = []
        def lookup(n):
            fetched.append(n)
            return original
        collector.identity(t, run, jobs, registry, lookup)
        self.assertEqual(fetched, [original["id"]])
        with self.assertRaisesRegex(ValueError, "detail conflicts"):
            collector.identity(t, run, jobs, registry, lambda _: {**original, "size_in_bytes": 0})
        with self.assertRaisesRegex(ValueError, "workflow identity differs"):
            collector.identity(t, run, jobs, registry, lambda _: {**original, "workflow_run": {"id": 1}})

    def test_bounded_nested_archive_and_refusals(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            pin = {"height": 2, "block_id": "fixture"}
            report = {"source": "fixture", "targets": [1,2,3], "head": pin}
            base = {n: b'{}' for n in collector.META}
            base.update({"head.json": json.dumps(pin).encode(), "state-waves.json": json.dumps(report).encode(),
                         "seals/00000.jsonl.gz": gzip.compress(b"{}\n{}\n"),
                         "snapshot/pages/" + "a"*96 + "-" + "b"*96 + ".json": b"{}"})
            def archive(data):
                native, full = root / "inner.zip", root / "outer.zip"
                with ZipFile(native, "w") as z:
                    for n,b in data.items(): z.writestr(n,b)
                with ZipFile(full, "w") as z: z.write(native, "native.zip")
                return full, {"filename":"native.zip","bytes":native.stat().st_size,"sha256":collector.sha(native),
                              "expanded_bytes":sum(map(len,data.values())),"members":len(data)}
            def check(data, trusted=pin, amend=None):
                file, size = archive(data)
                collector.check_history(file, {**size, **(amend or {})}, trusted, "fixture", account_targets=(1,2,3))
            check(base)
            for data, trusted, amend, reason in (
                (base, pin, {"sha256": "f"*64}, "digest"), (base, {"height":3}, None, "actual complete"),
                ({**base,"unexpected.json":b"{}"},pin,None,"inventory"),
                ({**base,"genesis.json":b'{"secret_key":"synthetic-control"}'},pin,None,"private"),
                ({**base,"seals/00000.jsonl.gz":gzip.compress(b'{"private_key":"synthetic-control"}\n')},pin,None,"private")):
                with self.subTest(reason=reason):
                    with self.assertRaisesRegex(ValueError, reason):
                        check(data, trusted, amend)


if __name__ == "__main__":
    unittest.main()
