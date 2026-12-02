import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from urllib.error import HTTPError
import zipfile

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
        self.assertEqual(elapsed, arrival)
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


if __name__ == "__main__":
    unittest.main()
