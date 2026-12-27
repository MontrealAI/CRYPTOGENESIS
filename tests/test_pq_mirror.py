import hashlib
from email.message import Message
from io import BytesIO
from http.client import IncompleteRead
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlsplit

from qualification import fetch_pq


DRIVE_FILE_ID = "1Gdah9nO48yoculepTMHIvy8p_8UTjkyo"
DRIVE_UUID = "423af49e-18ac-48f5-96f0-810dba2e9c4a"


class Download(BytesIO):
    def __init__(self, url, data, media_type="application/zip"):
        super().__init__(data)
        self.url = url
        self.headers = Message()
        self.headers["Content-Type"] = media_type

    def geturl(self):
        return self.url


def form(file_id=DRIVE_FILE_ID, action=fetch_pq.DRIVE_DOWNLOAD):
    fields = {"id": file_id, "export": "download", "confirm": "t", "uuid": DRIVE_UUID}
    return (f'<html><form id="download-form" action="{action}" method="get">'
            + "".join(f'<input type="hidden" name="{key}" value="{value}"/>' for key, value in fields.items())
            + '</form></html>').encode("ascii")


class PQMirrorTests(unittest.TestCase):
    def setUp(self):
        self.expected = b"test fixture standing in for pinned ZIP bytes"
        self.faest = fetch_pq.load_lock()[0]
        self.candidate = {**self.faest, "sha256": hashlib.sha256(self.expected).hexdigest()}

    def test_sqisign_fresh_archive_uses_bounded_download(self):
        from qualification import sqisign

        with TemporaryDirectory() as folder, patch.object(sqisign, "source_lock", return_value=self.candidate), \
                patch.object(fetch_pq, "monotonic", return_value=10), \
                patch.object(fetch_pq, "urlopen", return_value=Download(self.candidate["url"], self.expected)) as get:
            path = Path(folder) / "submission.zip"
            self.assertEqual(sqisign.fetch_archive(path), path)
            self.assertEqual(path.read_bytes(), self.expected)
            get.assert_called_once_with(self.candidate["url"], timeout=fetch_pq.TIMEOUT_SECONDS)

    def test_publisher_form_fallback_is_still_bound_to_original_digest(self):
        mirror = self.candidate["publisher_mirror"]["url"]
        calls = []

        def open_public(url, **_options):
            calls.append(url)
            if url == self.candidate["url"]:
                raise HTTPError(url, 403, "primary unavailable", None, None)
            if url == mirror:
                return Download(url, form(), "text/html")
            self.assertEqual(urlsplit(url).hostname, "drive.usercontent.google.com")
            self.assertEqual(parse_qs(urlsplit(url).query)["id"], [DRIVE_FILE_ID])
            return Download(url, self.expected)

        with TemporaryDirectory() as temporary, patch.object(fetch_pq, "urlopen", open_public):
            output = fetch_pq._fetch_one(Path(temporary), self.candidate)
            self.assertEqual(output.read_bytes(), self.expected)
            self.assertEqual(len(calls), 3)
            self.assertEqual(fetch_pq._fetch_one(Path(temporary), self.candidate), output)
            self.assertEqual(len(calls), 3)

    def test_publisher_bytes_with_wrong_digest_are_never_installed(self):
        def open_public(url, **_options):
            return Download(url, b"changed source")

        with TemporaryDirectory() as temporary, patch.object(fetch_pq, "urlopen", side_effect=open_public) as invoked:
            root = Path(temporary)
            with self.assertRaisesRegex(ValueError, "source digest mismatch"):
                fetch_pq._fetch_one(root, self.candidate)
            self.assertEqual(list(root.iterdir()), [])
            self.assertEqual(invoked.call_count, 2)

    def test_permanent_primary_and_transient_mirror_require_exact_bytes(self):
        primary, mirror = self.candidate["url"], self.candidate["publisher_mirror"]["url"]
        responses = [HTTPError(primary, 403, "unavailable", None, None),
                     HTTPError(mirror, 503, "busy", {"Retry-After": "3"}, None),
                     Download(mirror, self.expected)]
        with TemporaryDirectory() as tmp, patch.object(fetch_pq, "urlopen", side_effect=responses) as request, \
                patch.object(fetch_pq, "sleep") as wait:
            self.assertEqual(fetch_pq._fetch_one(Path(tmp), self.candidate).read_bytes(), self.expected)
            self.assertEqual([call.args[0] for call in request.call_args_list], [primary, mirror, mirror])
            wait.assert_called_once_with(3)

    def test_truncated_bytes_removed_before_fresh_request(self):
        url = self.candidate["url"]
        broken = Download(url, b"")
        broken.read = unittest.mock.Mock(side_effect=[b"partial", IncompleteRead(b"")])
        responses = [broken, URLError(TimeoutError()), Download(url, self.expected)]
        with TemporaryDirectory() as tmp, patch.object(fetch_pq, "urlopen", side_effect=responses), \
                patch.object(fetch_pq, "sleep") as wait:
            self.assertEqual(fetch_pq._fetch_one(Path(tmp), self.candidate).read_bytes(), self.expected)
            self.assertEqual([call.args[0] for call in wait.call_args_list], [1, 2])

    def test_exhausted_backoff_and_excess_retry_after_do_not_install(self):
        primary, mirror = self.candidate["url"], self.candidate["publisher_mirror"]["url"]
        failures = [HTTPError(primary, 429, "busy", {"Retry-After": "120"}, None)]
        failures.extend(HTTPError(mirror, 503, "busy", None, None) for _ in range(3))
        with TemporaryDirectory() as tmp, patch.object(fetch_pq, "urlopen", side_effect=failures) as request, \
                patch.object(fetch_pq, "sleep") as wait:
            with self.assertRaisesRegex(ValueError, "could not fetch exact"):
                fetch_pq._fetch_one(Path(tmp), self.candidate)
            self.assertEqual([call.args[0] for call in request.call_args_list], [primary] + [mirror]*3)
            self.assertEqual(wait.call_count, 2)
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_forms_requiring_authentication_or_redirecting_elsewhere_are_refused(self):
        rejected = (
            Download("https://drive.usercontent.google.com/uc", form(file_id="unexpected-file"), "text/html"),
            Download("https://drive.usercontent.google.com/uc", form(action="https://example.invalid/download"), "text/html"),
            Download("https://accounts.google.com/signin", form(), "text/html"),
            Download("https://drive.usercontent.google.com/uc", b"<html>Sign in</html>", "text/html"),
        )
        for response in rejected:
            with self.subTest(url=response.url):
                with self.assertRaises(ValueError):
                    fetch_pq._confirmed_download(response, DRIVE_FILE_ID)
