import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from urllib.error import HTTPError
import zipfile
from contextlib import redirect_stdout

from cryptogenesis import codec
from qualification import artifact_relay


def make_archive(role, *extra):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        for filename in (role + ".json", *extra):
            archive.writestr(filename, codec.canonical({"role": role}) + b"\n")
    return data.getvalue()


def sha(data):
    return "sha256:" + hashlib.sha256(data).hexdigest()


class DelayedRelay:
    def __init__(self):
        self.payloads = {i: make_archive(f"v{i}") for i in (1, 2)}
        self.listings = 0
        self.deliveries = {1: 0, 2: 0}
        self.requests = []
        self.omit_second = False

    def open(self, request, timeout):
        self.requests.append((request.host, request.get_header("Authorization")))
        url = request.full_url
        if "/runs/" in url:
            self.listings += 1
            members = {}
            for i, data in self.payloads.items():
                if i == 2 and (self.omit_second or self.listings < 3):
                    continue
                members[i] = {"name": f"sv-1-4-governance-v{i}", "id": i,
                              "size_in_bytes": len(data), "expired": False,
                              "digest": sha(data) if self.listings > 1 else None}
            return io.BytesIO(json.dumps({"artifacts": list(members.values())}).encode())
        if url.endswith("/zip"):
            index = url.rsplit("/", 2)[-2]
            raise HTTPError(url, 302, "redirect", {"Location": f"https://blob.example/{index}"}, None)
        index = int(url.rsplit("/", 1)[-1])
        self.deliveries[index] += 1
        if index == 2 and self.deliveries[index] == 1:
            raise HTTPError(url, 404, "pending", {}, None)
        return io.BytesIO(self.payloads[index])


class ArtifactRelayTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.api = DelayedRelay()
        self.now = 0

    def receive(self, timeout=30):
        def advance(by):
            self.now += by
        artifact_relay.receive("MontrealAI/CRYPTOGENESIS", 123, 1, 4, "governance",
                               ("v1", "v2"), self.root, "unit-test-token", opener=self.api,
                               clock=lambda: self.now, sleep=advance, timeout=timeout)

    def test_partial_lists_pending_digest_and_missing_blob_until_verified(self):
        (self.root / "v1.json").write_bytes(b'{"role":"v1"}\n')
        self.receive()
        self.assertEqual(self.api.deliveries, {1: 1, 2: 2})
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), ["v1.json", "v2.json"])
        for host, token in self.api.requests:
            self.assertEqual(token, "Bearer unit-test-token" if host == "api.github.com" else None)

    def test_incomplete_phase_times_out_with_missing_role(self):
        self.api.omit_second = True
        with self.assertRaisesRegex(TimeoutError, "governance-v2"):
            self.receive(timeout=19)
        self.assertFalse((self.root / "v2.json").exists())

    def test_registration_allows_host_startup_skew_with_bounded_protocol_phases(self):
        # The seventh-cohort witness upload finished 624 seconds after the earliest receiver began.
        elapsed = 0
        role = "w2"
        data = make_archive(role)
        phase = "register"
        arrival = 624
        def advance(seconds):
            nonlocal elapsed
            elapsed += seconds

        class StaggeredWitness:
            def open(self, request, timeout):
                if "/runs/" in request.full_url:
                    entries = [] if elapsed < arrival else [{
                        "name": f"sv-2-7-{phase}-{role}", "id": 12, "expired": False,
                        "size_in_bytes": len(data), "digest": sha(data),
                    }]
                    return io.BytesIO(json.dumps({"artifacts": entries}).encode())
                return io.BytesIO(data)

        def receive():
            artifact_relay.receive("MontrealAI/CRYPTOGENESIS", 123, 2, 7, phase, [role], self.root,
                                   "unit-test-token", opener=StaggeredWitness(), clock=lambda: elapsed, sleep=advance)

        receive()
        self.assertEqual((self.root / "w2.json").read_bytes(), b'{"role":"w2"}\n')
        self.assertLessEqual(arrival, elapsed)
        self.assertLessEqual(elapsed, arrival + 30)
        elapsed, phase = 0, "witness"
        with self.assertRaisesRegex(TimeoutError, "witness-w2"):
            receive()
        self.assertEqual(elapsed, 600)
        elapsed, arrival, phase = 0, 901, "register"
        with self.assertRaisesRegex(TimeoutError, "register-w2"):
            receive()
        self.assertEqual(elapsed, 900)

    def test_existing_message_conflict_is_fatal(self):
        (self.root / "v1.json").write_bytes(b'{"unexpected":1}\n')
        with self.assertRaisesRegex(ValueError, "conflicts"):
            self.receive()

    def test_single_exact_public_member_and_digest_required(self):
        good = make_archive("v1")
        with self.assertRaisesRegex(ValueError, "digest"):
            artifact_relay.public_message(good, "v1", sha(b""), len(good))
        for archive in [make_archive("v2"), make_archive("v1", "extra.json"), make_archive("nested/v1")]:
            with self.subTest(), self.assertRaises(ValueError):
                artifact_relay.public_message(archive, "v1", sha(archive), len(archive))


class ScheduledResponses:
    def __init__(self):
        self.now = 0
        self.calls = []
        self.handler = None
        self.epoch = 1_800_000_000

    def open(self, request, timeout):
        self.calls.append((self.now, request.full_url, request.get_header("If-none-match"), timeout))
        return self.handler(request)

    def advance(self, seconds):
        self.now += seconds

    def receive(self, root, roles=("v1",), timeout=240, cooldown_file=None):
        artifact_relay.receive("owner/repo", 17, 1, 7, "governance", roles, root, "test-token",
                               opener=self, clock=lambda: self.now, sleep=self.advance, timeout=timeout,
                               wall_clock=lambda: self.epoch + self.now, cooldown_file=cooldown_file)


def reply(data, headers=None):
    response = io.BytesIO(data)
    response.headers = headers or {}
    return response


def item(role):
    raw = make_archive(role)
    return {"name": "sv-1-7-governance-" + role, "id": int(role[1:]) + 1, "expired": False,
            "digest": sha(raw), "size_in_bytes": len(raw)}


class RateAwareRelayTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.api = ScheduledResponses()

    def test_partial_readiness_bounds_requests_and_sleep_without_shortening_cooldown(self):
        cooldown = self.root / "provider-cooldown"
        epoch = self.api.epoch
        roles = ("v1", "v2", "w0")

        def respond(request):
            if "/runs/" in request.full_url:
                rows = [dict(item(role), name="sv-1-7-ready-" + role) for role in roles[:2]]
                return reply(json.dumps({"artifacts": rows}).encode())
            if "/2/zip" in request.full_url:
                return reply(make_archive("v1"))
            # A backward UTC correction cannot lengthen the observed budget.
            self.api.epoch -= 3
            raise HTTPError(request.full_url, 429, "busy", {"Retry-After": "120"}, None)

        self.api.handler = respond
        with self.assertRaisesRegex(TimeoutError, "unsigned admission budget expired.*ready-w0"):
            artifact_relay.receive("owner/repo", 17, 1, 7, "ready", roles, self.root, "test-token",
                                   opener=self.api, clock=lambda: self.api.now, sleep=self.api.advance,
                                   wall_clock=lambda: self.api.epoch + self.api.now, timeout=4500,
                                   poll_interval=60, cooldown_file=cooldown,
                                   ready_cutoff=lambda role, notice: epoch + 8)
        self.assertEqual(self.api.now, 8)
        self.assertEqual([call[-1] for call in self.api.calls], [12, 12, 8])
        self.assertEqual(int(cooldown.read_text()), self.api.epoch + 120)

    def test_readiness_cutoff_is_disallowed_for_signed_phases(self):
        with self.assertRaisesRegex(ValueError, "outside admission"):
            artifact_relay.receive("owner/repo", 17, 1, 7, "register", ("v1",), self.root, "test-token",
                                   opener=self.api, ready_cutoff=lambda role, notice: 0)
        self.assertEqual(self.api.calls, [])

    def test_unchanged_page_is_conditional_and_does_not_hide_new_page_two(self):
        unrelated = [{"name": "unrelated-" + str(i)} for i in range(99)]
        first = [item("v1"), *unrelated]
        second_polls = 0

        def respond(request):
            nonlocal second_polls
            url = request.full_url
            if "per_page=100&page=1" in url:
                if request.get_header("If-none-match"):
                    raise HTTPError(url, 304, "unchanged", {}, None)
                return reply(json.dumps({"artifacts": first}).encode(), {"ETag": '"page-one"'})
            if "per_page=100&page=2" in url:
                second_polls += 1
                if second_polls == 2:
                    self.assertEqual(request.get_header("If-none-match"), '"page-two"')
                    raise HTTPError(url, 304, "unchanged", {}, None)
                records = [item("v2")] if second_polls == 3 else []
                return reply(json.dumps({"artifacts": records}).encode(), {"ETag": '"page-two"'})
            self.assertIsNone(request.get_header("If-none-match"))
            return reply(make_archive("v1" if "/2/zip" in url else "v2"))

        self.api.handler = respond
        self.api.receive(self.root, ("v1", "v2"))
        self.assertEqual(second_polls, 3)
        self.assertEqual(sum("/2/zip" in url for _, url, _, _ in self.api.calls), 1)
        self.assertTrue((self.root / "v2.json").exists())

    def test_primary_reset_pauses_whole_batch_and_persists_across_phase_deadlines(self):
        cooldown = self.root / "provider-cooldown"
        def respond(request):
            url = request.full_url
            if "/runs/" in url:
                return reply(json.dumps({"artifacts": [item("v1"), item("v2")]}).encode())
            if self.api.now < 101:
                raise HTTPError(url, 403, "primary", {"X-RateLimit-Remaining": "0",
                                "X-RateLimit-Reset": str(self.api.epoch + 100), "Retry-After": "9",
                                "X-RateLimit-Resource": "core"}, None)
            return reply(make_archive("v1" if "/2/zip" in url else "v2"))

        self.api.handler = respond
        log = io.StringIO()
        with redirect_stdout(log), self.assertRaisesRegex(TimeoutError, "governance-v1"):
            self.api.receive(self.root, ("v1", "v2"), timeout=30, cooldown_file=cooldown)
        self.assertRegex(log.getvalue(), r"missing metadata: \[\].*archive HTTP 403")
        self.assertIn("'resource': 'core'", log.getvalue())
        self.assertEqual(self.api.now, 30)
        self.assertEqual(len(self.api.calls), 2)
        self.assertFalse((self.root / "v2.json").exists())
        self.api.receive(self.root, ("v1", "v2"), timeout=100, cooldown_file=cooldown)
        self.assertEqual([time for time, _, _, _ in self.api.calls], [0, 0, 101, 101, 101])

    def test_secondary_limit_without_headers_backs_off_and_plain_forbidden_is_fatal(self):
        def respond(request):
            if self.api.now < 180:
                body = io.BytesIO(b'{"message":"You have exceeded a secondary rate limit."}')
                raise HTTPError(request.full_url, 403, "forbidden", {}, body)
            if "/runs/" in request.full_url:
                self.assertIn("name=sv-1-7-governance-v1", request.full_url)
                return reply(json.dumps({"artifacts": [item("v1")]}).encode())
            return reply(make_archive("v1"))

        self.api.handler = respond
        self.api.receive(self.root)
        self.assertEqual([t for t, _, _, _ in self.api.calls], [0, 60, 180, 180])
        def forbidden(request):
            raise HTTPError(request.full_url, 403, "secret token should stay private", {},
                            io.BytesIO(b'{"message":"Resource not accessible by integration"}'))
        self.api.handler = forbidden
        with self.assertRaisesRegex(RuntimeError, r"artifact relay refused the request \(list HTTP 403\)"):
            self.api.receive(self.root)

    def test_exhausted_last_authorization_can_finish_its_signed_download(self):
        cooldown = self.root / "provider-cooldown"
        def respond(request):
            if "/runs/" in request.full_url:
                return reply(json.dumps({"artifacts": [item("v1")]}).encode())
            if request.host == "api.github.com":
                headers = {"Location": "https://storage.example/message", "X-RateLimit-Remaining": "0",
                           "X-RateLimit-Reset": str(self.api.epoch + 90)}
                raise HTTPError(request.full_url, 302, "signed", headers, None)
            self.assertIsNone(request.get_header("Authorization"))
            return reply(make_archive("v1"))
        self.api.handler = respond
        self.api.receive(self.root, cooldown_file=cooldown)
        self.assertEqual(self.api.now, 0)
        self.assertEqual(int(cooldown.read_text()), self.api.epoch + 91)

    def test_signed_storage_retry_after_and_last_request_stay_inside_phase_budget(self):
        from email.utils import formatdate
        def respond(request):
            if "/runs/" in request.full_url:
                return reply(json.dumps({"artifacts": [item("v1")]}).encode())
            if request.host == "api.github.com":
                raise HTTPError(request.full_url, 302, "signed", {"Location": "https://storage.example/msg"}, None)
            raise HTTPError(request.full_url, 503, "unavailable",
                            {"Retry-After": formatdate(self.api.epoch + 900, usegmt=True)}, None)
        self.api.handler = respond
        log = io.StringIO()
        with redirect_stdout(log), self.assertRaisesRegex(TimeoutError, "governance-v1"):
            self.api.receive(self.root, timeout=10)
        self.assertIn("storage HTTP 503", log.getvalue())
        self.assertEqual(self.api.now, 10)
        self.assertEqual(len(self.api.calls), 3)
        self.assertTrue(all(x[-1] <= 10 for x in self.api.calls))

    def test_storage_throttle_reset_is_honored_without_treating_it_as_api_quota(self):
        def respond(request):
            if "/runs/" in request.full_url:
                return reply(json.dumps({"artifacts": [item("v1")]}).encode())
            if request.host == "api.github.com":
                raise HTTPError(request.full_url, 302, "signed", {"Location": "https://storage.example/msg"}, None)
            if self.api.now < 71:
                raise HTTPError(request.full_url, 429, "storage throttle", {
                    "X-RateLimit-Remaining": "0", "X-RateLimit-Reset": str(self.api.epoch + 70),
                }, None)
            return reply(make_archive("v1"))
        self.api.handler = respond
        log = io.StringIO()
        with redirect_stdout(log):
            self.api.receive(self.root)
        self.assertEqual([t for t, _, _, _ in self.api.calls], [0, 0, 0, 71, 71])
        self.assertIn("last GitHub rate headers={}", log.getvalue())

    def test_metadata_without_etag_reduces_idle_requests_and_retains_deadline(self):
        self.api.handler = lambda _: reply(b'{"artifacts":[]}')
        log = io.StringIO()
        with redirect_stdout(log), self.assertRaisesRegex(TimeoutError, "governance-v1"):
            self.api.receive(self.root, timeout=80)
        self.assertRegex(log.getvalue(), "missing metadata:.*governance-v1")
        self.assertEqual([t for t, _, _, _ in self.api.calls], [0, 6, 18, 42, 72])
        self.assertEqual(self.api.now, 80)


if __name__ == "__main__":
    unittest.main()
