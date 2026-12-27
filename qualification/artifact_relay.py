"""Bounded GitHub Actions relay for immutable, single-message ceremony artifacts."""

import hashlib
import io
import json
import math
import re
import stat
import time
import zipfile
from collections import Counter
from email.utils import parsedate_to_datetime
from http.client import IncompleteRead
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from cryptogenesis import codec, wallet

MAX_ZIP = codec.MAX_BYTES + 65536
REDIRECTS = {301, 302, 303, 307, 308}
PHASE_TIMEOUT = 10 * 60
PROTOCOL_TIMEOUT = 25 * 60
REGISTRATION_TIMEOUT = PROTOCOL_TIMEOUT - PHASE_TIMEOUT


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, *_arguments):
        return None


class Pending(Exception):
    """Retryable relay availability failure."""


def _integer(headers, name):
    value = headers.get(name, "")
    return int(value) if isinstance(value, str) and re.fullmatch(r"[0-9]{1,16}", value) else None


def _retry_delay(headers, now):
    delay = _integer(headers, "Retry-After")
    if delay is not None:
        return delay
    try:
        return max(0, math.ceil(parsedate_to_datetime(headers["Retry-After"]).timestamp() - now))
    except (KeyError, ValueError, TypeError, OverflowError):
        return None


class RelayRequests:
    """Serial requests for one phase. Pin only authenticated API metadata."""

    def __init__(self, opener, token, deadline, clock, wall_clock, cooldown_file):
        self.opener = opener
        self.token = token
        self.deadline = deadline
        self.expires_at = None
        self.clock = clock
        self.wall_clock = wall_clock
        self.cooldown_file = cooldown_file
        self.not_before = 0
        if cooldown_file is not None and cooldown_file.exists():
            self.not_before = int(cooldown_file.read_text(encoding="ascii"))
        self.monotonic_resume = clock() + max(0, self.not_before - wall_clock())
        self.pages = {}
        self.requests = Counter()
        self.retries = Counter()
        self.last_rate = {}
        self.secondary_failures = 0
        self.minimum_listing_interval = 0

    def pause(self, seconds):
        # A retry signal ends this role's current batch, including the remaining
        # ZIP authorizations. The next phase on this same VM observes the same floor.
        self.monotonic_resume = max(self.monotonic_resume, self.clock() + seconds)
        floor = math.ceil(self.wall_clock() + seconds)
        if floor > self.not_before:
            self.not_before = floor
            if self.cooldown_file is not None:
                self.cooldown_file.parent.mkdir(parents=True, exist_ok=True)
                temporary = self.cooldown_file.with_suffix(".tmp")
                temporary.write_text(str(floor), encoding="ascii")
                temporary.replace(self.cooldown_file)

    def cooldown(self):
        return max(0, self.not_before - self.wall_clock(), self.monotonic_resume - self.clock())

    def observe_api(self, headers):
        resource = headers.get("X-RateLimit-Resource", "")
        if re.fullmatch(r"[a-z][a-z0-9_]{0,39}", resource):
            self.last_rate["resource"] = resource
        for key in ("Limit", "Remaining", "Reset"):
            value = _integer(headers, "X-RateLimit-" + key)
            if value is not None:
                self.last_rate[key.lower()] = value
        if _integer(headers, "X-RateLimit-Remaining") == 0:
            reset = _integer(headers, "X-RateLimit-Reset")
            # An incomplete header set is still a real depletion observation.
            self.pause(max(1, reset - self.wall_clock() + 1) if reset else 60)

    def note_rate_limit(self, headers, label):
        delay = _retry_delay(headers, self.wall_clock())
        reset = _integer(headers, "X-RateLimit-Reset")
        if _integer(headers, "X-RateLimit-Remaining") == 0 and reset is not None:
            delay = max(delay or 0, reset - self.wall_clock() + 1)
        if delay is None:
            delay = 60 * 2 ** min(self.secondary_failures, 5)
        self.secondary_failures += 1
        self.pause(max(1, delay))
        print(f"artifact relay {label}; next request at or after UTC epoch {self.not_before}", flush=True)

    def remaining(self):
        now = self.clock()
        if self.expires_at is not None:
            # A peer's UTC cutoff can only shorten the local monotonic budget.
            # Keep the shorter bound even if the wall clock moves backwards.
            self.deadline = min(self.deadline, now + (self.expires_at - self.wall_clock()))
        return self.deadline - now

    def get(self, url, limit, *, archive=False, etag=None):
        for hop in range(4):
            remaining = self.remaining()
            if remaining <= 0:
                raise Pending("phase deadline")
            if hop == 0 and self.cooldown() > 0:
                raise Pending("provider cooldown")
            stage = "storage" if hop else ("archive" if archive else "list")
            self.requests[stage] += 1
            request = Request(url, headers={"User-Agent": "cryptogenesis-ceremony"})
            if hop == 0:
                if self.token:
                    request.add_unredirected_header("Authorization", "Bearer " + self.token)
                if etag:
                    request.add_unredirected_header("If-None-Match", etag)
            try:
                with self.opener.open(request, timeout=min(12, remaining)) as response:
                    headers = getattr(response, "headers", {})
                    if hop == 0:
                        self.observe_api(headers)
                    raw = response.read(limit + 1)
            except HTTPError as exc:
                with exc:
                    code, headers = exc.code, exc.headers
                    if hop == 0:
                        self.observe_api(headers)
                    if code == 304 and not archive and etag:
                        self.requests["unchanged"] += 1
                        return None, headers
                    if code in REDIRECTS and archive:
                        location = headers.get("Location", "")
                        target = urlsplit(location)
                        if (target.scheme != "https" or not target.hostname or target.username is not None
                                or target.password is not None or target.port not in (None, 443) or target.fragment):
                            raise ValueError("invalid signed artifact redirect") from None
                        url = location
                        continue
                    label = f"{stage} HTTP {code}"
                    limited = (code == 429 or code == 403 and (
                        _retry_delay(headers, self.wall_clock()) is not None
                        or hop == 0 and (_integer(headers, "X-RateLimit-Remaining") == 0
                                        or b"rate limit" in exc.read(4096).lower())))
                    if limited:
                        self.note_rate_limit(headers, label)
                    if limited or code in {404, 408, 409, 410, 422, 425, 500, 502, 503, 504} or code == 403 and hop:
                        delay = _retry_delay(headers, self.wall_clock())
                        if delay is not None:
                            self.pause(delay)
                        raise Pending(label) from None
                    raise RuntimeError(f"artifact relay refused the request ({label})") from None
            except (OSError, URLError, IncompleteRead):
                raise Pending(f"{stage} temporary transport error") from None
            if self.remaining() <= 0:
                raise Pending("phase deadline")
            if len(raw) > limit:
                raise ValueError("artifact relay response exceeds its size limit")
            if hop == 0:
                self.secondary_failures = 0
            return raw, headers
        raise ValueError("too many signed artifact redirects")

    def listing(self, url):
        etag, prior = self.pages.get(url, (None, None))
        raw, headers = self.get(url, codec.MAX_BYTES, etag=etag)
        interval = _integer(headers, "X-Poll-Interval")
        if interval is not None:
            self.minimum_listing_interval = max(self.minimum_listing_interval, interval)
        if raw is None:
            return prior
        items = json.loads(raw)["artifacts"]
        self.pages[url] = (headers.get("ETag"), items)
        return items

    def diagnostics(self):
        return (f"requests={dict(self.requests)}, retries={dict(self.retries)}, "
                f"last GitHub rate headers={self.last_rate}, next allowed epoch={self.not_before}")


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


def api_root(repo, run):
    if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*/[A-Za-z0-9][A-Za-z0-9_.-]*", repo)
            or type(run) is not int or run < 1):
        raise ValueError("invalid repository or run identifier")
    return f"https://api.github.com/repos/{repo}/actions"


def receive(repo, run, attempt, count, phase, roles, directory, token, *, opener=None,
            clock=time.monotonic, sleep=time.sleep, timeout=None, poll_interval=6,
            wall_clock=time.time, cooldown_file=None, ready_cutoff=None):
    """Return only when the named message for every expected role has been verified."""
    api = api_root(repo, run)
    if type(attempt) is not int or attempt < 1:
        raise ValueError("invalid repository or run identifier")
    expected = {f"sv-{attempt}-{count}-{phase}-{role}": role for role in roles}
    opener = opener or build_opener(NoRedirects())
    if timeout is None:
        timeout = REGISTRATION_TIMEOUT if phase == "register" else PHASE_TIMEOUT
    deadline = clock() + timeout
    client = RelayRequests(opener, token, deadline, clock, wall_clock, cooldown_file)

    def check_ready(role, notice):
        cutoff = ready_cutoff(role, notice)
        if client.expires_at is None or cutoff < client.expires_at:
            client.expires_at = cutoff
        if client.remaining() <= 0:
            raise TimeoutError(f"unsigned admission budget expired at readiness notice for {role}")

    if ready_cutoff is not None:
        if phase != "ready":
            raise ValueError("readiness cutoff outside admission")
        # A resumed wait must respect a previously observed cutoff. Existing
        # files still need a fresh match against the pinned artifact below.
        for role in expected.values():
            path = directory / (role + ".json")
            if path.exists():
                check_ready(role, wallet.read_json(path))

    pins = {}
    received = set()
    idle_delay = poll_interval
    while client.remaining() > 0:
        progress = len(pins) + len(received)
        try:
            if pins.keys() != expected.keys():
                for page in range(1, 11):
                    url = f"{api}/runs/{run}/artifacts?per_page=100&page={page}"
                    if len(expected) == 1:
                        url += "&" + urlencode({"name": next(iter(expected))})
                    batch = client.listing(url)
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
                    raw, _ = client.get(f"{api}/artifacts/{artifact_id}/zip", size, archive=True)
                    message = public_message(raw, expected[name], digest, size)
                except Pending as exc:
                    client.retries[str(exc)] += 1
                    if client.cooldown() > 0:
                        break
                    continue
                if ready_cutoff is not None:
                    check_ready(expected[name], message)
                path = directory / (expected[name] + ".json")
                if path.is_symlink():
                    raise ValueError("relay destination is a symbolic link")
                if path.exists():
                    if path.read_bytes() != codec.canonical(message) + b"\n":
                        raise ValueError("existing participant message conflicts with downloaded artifact")
                else:
                    wallet.write_json(path, message)
                received.add(name)
            if received == expected.keys() and clock() <= deadline:
                if ready_cutoff is not None and client.remaining() <= 0:
                    break
                print(f"artifact relay {phase}: {len(received)} verified; {client.diagnostics()}", flush=True)
                return
        except Pending as exc:
            client.retries[str(exc)] += 1
        changed = progress != len(pins) + len(received)
        if changed:
            idle_delay = poll_interval
        delay = max(idle_delay, client.minimum_listing_interval, client.cooldown())
        sleep(min(delay, max(0, client.remaining())))
        if not changed:
            idle_delay = min(max(30, poll_interval), 2 * idle_delay)
    missing = sorted(expected.keys() - received)
    unlisted = sorted(expected.keys() - pins.keys())
    print(f"artifact relay {phase}: missing metadata: {unlisted}; {client.diagnostics()}", flush=True)
    if ready_cutoff is not None:
        raise TimeoutError(f"unsigned admission budget expired; missing verified messages: {missing}")
    raise TimeoutError(f"artifact relay deadline; missing verified messages: {missing}")
