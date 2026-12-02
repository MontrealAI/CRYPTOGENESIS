"""Bounded GitHub Actions relay for immutable, single-message ceremony artifacts."""

import hashlib
import io
import json
import re
import stat
import time
import zipfile
from http.client import IncompleteRead
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from cryptogenesis import codec, wallet

MAX_ZIP = codec.MAX_BYTES + 65536
REDIRECTS = {301, 302, 303, 307, 308}
PHASE_TIMEOUT = 10 * 60
# Hosted participants have a 25-minute job budget. Preserve ten minutes for
# the signed protocol after rendezvous, including verification and publication.
REGISTRATION_TIMEOUT = 25 * 60 - PHASE_TIMEOUT


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, *_arguments):
        return None


class Pending(Exception):
    """Retryable relay availability failure."""


def _get(opener, url, token, limit, *, signed=False):
    for hop in range(4):
        request = Request(url, headers={"User-Agent": "cryptogenesis-ceremony"})
        if token and hop == 0:
            request.add_unredirected_header("Authorization", "Bearer " + token)
        try:
            with opener.open(request, timeout=12) as response:
                raw = response.read(limit + 1)
        except HTTPError as exc:
            with exc:
                code = exc.code
                if code in REDIRECTS and signed:
                    location = exc.headers.get("Location", "")
                    target = urlsplit(location)
                    if (target.scheme != "https" or not target.hostname or target.username is not None
                            or target.password is not None or target.port not in (None, 443) or target.fragment):
                        raise ValueError("invalid signed artifact redirect") from None
                    url = location
                    continue
                if (code in {404, 408, 409, 410, 422, 425, 429, 500, 502, 503, 504}
                        or code == 403 and (hop or exc.headers.get("Retry-After")
                                            or exc.headers.get("X-RateLimit-Remaining") == "0")):
                    raise Pending(f"HTTP {code}") from None
                raise RuntimeError(f"artifact relay refused the request (HTTP {code})") from None
        except (OSError, URLError, IncompleteRead):
            raise Pending("temporary transport error") from None
        if len(raw) > limit:
            raise ValueError("artifact relay response exceeds its size limit")
        return raw
    raise ValueError("too many signed artifact redirects")


def public_message(raw, role, digest, size):
    if len(raw) != size:
        raise Pending("archive length differs from advertised size")
    if "sha256:" + hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("artifact archive digest mismatch")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        if len(entries) != 1:
            raise ValueError("artifact must contain one public message")
        entry = entries[0]
        if (entry.orig_filename != role + ".json" or entry.is_dir() or entry.flag_bits & 1
                or stat.S_IFMT(entry.external_attr >> 16) not in (0, stat.S_IFREG)
                or not 0 < entry.file_size <= codec.MAX_BYTES + 1):
            raise ValueError("invalid public message archive member")
        with archive.open(entry) as stream:
            data = stream.read(codec.MAX_BYTES + 2)
        if len(data) != entry.file_size or not data.endswith(b"\n"):
            raise ValueError("invalid public message length or framing")
        message = codec.loads(data[:-1])
        if not isinstance(message, dict) or codec.canonical(message) + b"\n" != data:
            raise ValueError("invalid public message encoding")
        return message


def receive(repo, run, attempt, count, phase, roles, directory, token, *, opener=None,
            clock=time.monotonic, sleep=time.sleep, timeout=None):
    """Return only when the named message for every expected role has been verified."""
    if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*/[A-Za-z0-9][A-Za-z0-9_.-]*", repo)
            or min(run, attempt) < 1):
        raise ValueError("invalid repository or run identifier")
    api = f"https://api.github.com/repos/{repo}/actions"
    expected = {f"sv-{attempt}-{count}-{phase}-{role}": role for role in roles}
    opener = opener or build_opener(NoRedirects())
    if timeout is None:
        timeout = REGISTRATION_TIMEOUT if phase == "register" else PHASE_TIMEOUT
    deadline = clock() + timeout
    pins = {}
    received = set()
    while clock() < deadline:
        try:
            if pins.keys() != expected.keys():
                for page in range(1, 11):
                    url = f"{api}/runs/{run}/artifacts?per_page=100&page={page}"
                    batch = json.loads(_get(opener, url, token, codec.MAX_BYTES))["artifacts"]
                    for item in batch:
                        name = item["name"]
                        if name not in expected or item["expired"] or not item.get("digest"):
                            continue
                        pin = (item["id"], item["digest"], item["size_in_bytes"])
                        if (type(pin[0]) is not int or pin[0] < 1 or type(pin[2]) is not int
                                or not 0 < pin[2] <= MAX_ZIP or not re.fullmatch(r"sha256:[0-9a-f]{64}", pin[1])):
                            raise ValueError("invalid GitHub artifact metadata")
                        if pins.setdefault(name, pin) != pin:
                            raise ValueError("conflicting immutable artifact metadata")
                    if len(batch) < 100:
                        break
            for name, (artifact_id, digest, size) in pins.items():
                if name in received:
                    continue
                try:
                    raw = _get(opener, f"{api}/artifacts/{artifact_id}/zip", token, size, signed=True)
                    message = public_message(raw, expected[name], digest, size)
                except Pending:
                    continue
                path = directory / (expected[name] + ".json")
                if path.is_symlink():
                    raise ValueError("relay destination is a symbolic link")
                if path.exists():
                    if path.read_bytes() != codec.canonical(message) + b"\n":
                        raise ValueError("existing participant message conflicts with downloaded artifact")
                else:
                    wallet.write_json(path, message)
                received.add(name)
            if received == expected.keys():
                return
        except Pending:
            pass
        sleep(min(6, max(0, deadline - clock())))
    raise TimeoutError(f"artifact relay deadline; missing verified messages: {sorted(expected.keys() - received)}")
