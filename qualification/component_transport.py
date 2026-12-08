"""Bounded native TEST proof reads over the existing pinned TLS transport."""

from collections import OrderedDict
from contextlib import suppress
from http.client import HTTPConnection, HTTPException, HTTPResponse
import re
from socket import SHUT_RDWR, socket
from ssl import SSLError
from threading import Lock, Timer
from time import monotonic

from cryptogenesis.codec import MAX_BYTES, loads
from cryptogenesis.ledger import LedgerError
from cryptogenesis.peer_tls import CONNECTION_BUDGET, _Connection, _remote_pin
from cryptogenesis.research_storage import directory, read_bounded, retain_bytes, sha256

from . import proof_components as proofs
from .distributed_peer import _Handler


PROGRESS_PATH = "/proof-progress"
SEAL_PATH = re.compile(r"/proof-seal/([0-9]{1,19})\Z")
PAGE_PATH = re.compile(r"/proof-page/([0-9a-f]{64})\Z")
TAG = re.compile(r'"[0-9a-f]{64}"\Z')
PAGE_TYPE = "application/octet-stream"
MANIFEST_TYPE = "application/json"
CACHE_PAGES = 2 * proofs.MAX_PARTS


def tag_for(raw):
    return '"' + sha256(raw) + '"'


class ComponentConnection(_Connection):
    """Interrupt an expired socket without clearing an in-flight SSL object."""

    def connect(self):
        started = monotonic()
        HTTPConnection.connect(self)
        self.sock = self.context.wrap_socket(self.sock, server_hostname=self.endpoint.name,
                                             do_handshake_on_connect=False)
        remaining = CONNECTION_BUDGET - (monotonic() - started)
        if remaining <= 0:
            raise TimeoutError("component TLS exchange deadline expired")
        connected = self.sock

        def interrupt():
            with suppress(OSError):
                # SSLSocket.shutdown clears _sslobj. A timer must not mutate
                # that object while the request thread is entering OpenSSL.
                socket.shutdown(connected, SHUT_RDWR)

        self.timer = Timer(remaining, interrupt)
        self.timer.daemon = True
        self.timer.start()
        connected.do_handshake()
        if _remote_pin(connected) not in self.endpoint.pins():
            raise SSLError("server leaf differs from the configured peer pin")


class ComponentHandler(_Handler):
    def do_GET(self):
        page = PAGE_PATH.fullmatch(self.path)
        seal = SEAL_PATH.fullmatch(self.path)
        if not (page or seal or self.path in (PROGRESS_PATH, "/transfer-intake")):
            return super().do_GET()
        reader = getattr(self.server, "component_read", None)
        try:
            body = reader(self.path, page, seal) if reader is not None else None
        except (OSError, ValueError):
            body = None
        if body is None:
            return self._reply(404)
        tag = None if page else tag_for(body)
        if tag is not None and self.headers.get_all("If-None-Match") == [tag]:
            return self._reply(304, tag=tag)
        self._reply(200, body, PAGE_TYPE if page else MANIFEST_TYPE, tag)

    def _reply(self, status, body=b"", media=None, tag=None):
        with suppress(OSError):
            self.send_response(status)
            self.send_header("Content-Length", str(len(body)))
            if media is not None:
                self.send_header("Content-Type", media)
            if tag is not None:
                self.send_header("ETag", tag)
            self.end_headers()
            if body:
                self.wfile.write(body)


class PageCache:
    """Bounded, restartable storage for verified public page bytes."""

    def __init__(self, root, *, capacity=CACHE_PAGES):
        self.root = directory(root)
        self.capacity = capacity
        self.entries = OrderedDict()
        # Committed pages survive process restart. Orphan temporary files do
        # not correspond to any committed page and can be discarded.
        for path in self.root.glob(".record-*"):
            path.unlink()
        for path in sorted(self.root.glob("*.bin"), key=lambda item: item.stat().st_mtime_ns):
            if proofs.PART_ID.fullmatch(path.stem):
                self.entries[path.stem] = path
        self._trim(self.capacity)

    def _trim(self, limit):
        while len(self.entries) > limit:
            _, victim = self.entries.popitem(last=False)
            victim.unlink(missing_ok=True)

    def read(self, identity, size):
        path = self.entries.get(identity)
        if path is None:
            return None
        try:
            raw = read_bounded(path, size)
            if len(raw) == size and sha256(raw) == identity:
                self.entries.move_to_end(identity)
                return raw
        except (OSError, ValueError):
            pass
        self.entries.pop(identity)
        path.unlink(missing_ok=True)
        return None

    def store(self, identity, raw):
        if not 0 < len(raw) <= proofs.PAGE_BYTES or sha256(raw) != identity:
            raise LedgerError("remote native proof page failed its content identity")
        if self.read(identity, len(raw)) is None:
            self._trim(self.capacity - 1)
            retain_bytes(self.root, raw)
            self.entries[identity] = self.root / (identity + ".bin")


class ComponentPull:
    def __init__(self, client, cache):
        self.context = client.context
        self.cache = cache
        self.seen = {}
        self.lock = Lock()
        self.metrics = dict(requests=0, bodies=0, body_bytes=0, unchanged=0, rejected=0, cache_hits=0)

    def count(self, **values):
        with self.lock:
            for name, value in values.items():
                self.metrics[name] += value

    def read(self, endpoint, path, limit, media, expected_tag=None):
        connection = ComponentConnection(endpoint, self.context)
        headers = {"Accept": media}
        if expected_tag is not None:
            headers["If-None-Match"] = expected_tag
        self.count(requests=1)
        try:
            connection.request("GET", path, headers=headers)
            with HTTPResponse(connection.sock, method="GET") as response:
                response.begin()
                tags = response.headers.get_all("ETag", [])
                lengths = response.headers.get_all("Content-Length", [])
                if response.status == 304 and not response.chunked and expected_tag is not None \
                        and tags == [expected_tag] and lengths == ["0"]:
                    self.count(unchanged=1)
                    return None, None
                if (response.status != 200 or response.chunked or
                        response.headers.get_all("Content-Type", []) != [media] or
                        len(lengths) != 1 or not re.fullmatch(r"[0-9]{1,7}", lengths[0])):
                    return None, None
                length = int(lengths[0])
                if not 0 < length <= limit:
                    self.count(rejected=1)
                    return None, None
                body = response.read(length)
                self.count(body_bytes=len(body), bodies=1)
                if len(body) != length or (media == MANIFEST_TYPE and
                        (len(tags) != 1 or not TAG.fullmatch(tags[0]) or tags[0] != tag_for(body))):
                    self.count(rejected=1)
                    return None, None
                return body, tags[0] if tags else None
        except (OSError, HTTPException, ValueError):
            return None, None
        finally:
            connection.finish()

    def intake(self, endpoint):
        key = endpoint, "/transfer-intake"
        return self.read(endpoint, key[1], MAX_BYTES, MANIFEST_TYPE, self.seen.get(key))

    def queue(self, endpoint, reading):
        raw, tag = reading
        if raw is not None:
            value = loads(raw)
            self.seen[endpoint, "/transfer-intake"] = tag
            return value

    def discovery(self, endpoint, scope, kind):
        path = PROGRESS_PATH if kind == "progress" else f"/proof-seal/{scope['height']}"
        key = endpoint, path
        return self.read(endpoint, path, MAX_BYTES, MANIFEST_TYPE, self.seen.get(key))

    def packet(self, endpoint, scope, kind, *, alternate=None, reading=None):
        raw, tag = self.discovery(endpoint, scope, kind) if reading is None else reading
        if raw is None:
            return None

        def page(identity, size):
            retained = self.cache.read(identity, size)
            if retained is not None:
                self.count(cache_hits=1)
                return retained
            for source in (endpoint, alternate) if alternate is not None else (endpoint,):
                content, _ = self.read(source, f"/proof-page/{identity}", size, PAGE_TYPE)
                if content is not None and len(content) == size and sha256(content) == identity:
                    self.cache.store(identity, content)
                    return content
            raise LedgerError("remote native proof is incomplete")

        value = proofs.reconstruct(raw, page, kind, scope)
        if kind == "progress":
            self.seen[endpoint, PROGRESS_PATH] = tag
        return value
