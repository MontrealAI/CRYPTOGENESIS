"""Bounded native TEST proof reads over the existing pinned TLS transport."""

from collections import OrderedDict
from contextlib import suppress
from http.client import HTTPConnection, HTTPException, HTTPResponse
from itertools import batched
import re
from os import replace
from socket import SHUT_RDWR, socket
from ssl import SSLError
from struct import Struct
from threading import Lock, Timer
from time import monotonic

from cryptogenesis.codec import MAX_BYTES, canonical, loads
from cryptogenesis.ledger import LedgerError
from cryptogenesis.peer_tls import CONNECTION_BUDGET, _Connection, _remote_pin
from cryptogenesis.research_storage import directory, read_bounded, retain_bytes, sha256
from cryptogenesis.wallet_storage import AlreadyLocked, private_lock

from . import proof_components as proofs
from .distributed_peer import _Handler


PROGRESS_PATH = "/proof-progress"
SEAL_PATH = re.compile(r"/proof-seal/([0-9]{1,19})\Z")
PAGE_PATH = re.compile(r"/proof-page/([0-9a-f]{64})\Z")
PAGE_BATCH_PATH = re.compile(r"/proof-pages/([0-9a-f]{64}(?:,[0-9a-f]{64}){1,7})\Z")
PAGE_BATCH_SIZE = 8
PAGE_LENGTH = Struct("!I")
POLL_PATH = re.compile(r"/proof-poll/([1-9][0-9]{0,18})\Z")
INVENTORY_PATH = re.compile(r"/proof-inventory/([1-9][0-9]{0,18})\Z")
TAG = re.compile(r'"[0-9a-f]{64}"\Z')
PAGE_TYPE = "application/octet-stream"
MANIFEST_TYPE = "application/json"
CACHE_PAGES = 2 * proofs.MAX_PARTS
SHARED_CACHE_SLOTS = 512
SHARED_SEAL_SLOTS = 128
POLL_HEADER = Struct("!III")
POLL_LIMIT = POLL_HEADER.size + 3 * MAX_BYTES
POLL_TAGS = ("X-Sovereign-Seal-Tag", "X-Sovereign-Intake-Tag", "X-Sovereign-Progress-Tag")
INVENTORY = Struct("!B32s32s32s")


class IncompleteProof(LedgerError):
    """No authenticated source returned the requested content-addressed page."""


def tag_for(raw):
    return '"' + sha256(raw) + '"'


def poll_routes(height):
    return f"/proof-seal/{height}", "/transfer-intake", PROGRESS_PATH


def encode_poll(parts):
    lengths = tuple(len(part) for part in parts)
    if len(lengths) != 3 or any(length > MAX_BYTES for length in lengths):
        raise LedgerError("component poll contains an oversized or unexpected part")
    return POLL_HEADER.pack(*lengths) + b"".join(parts)


def decode_poll(raw, height):
    if len(raw) < POLL_HEADER.size:
        raise LedgerError("component poll is missing its lengths")
    lengths = POLL_HEADER.unpack_from(raw)
    if any(length > MAX_BYTES for length in lengths) or sum(lengths) + POLL_HEADER.size != len(raw):
        raise LedgerError("component poll lengths differ from its body")
    result = {}
    offset = POLL_HEADER.size
    for path, length in zip(poll_routes(height), lengths, strict=True):
        if length:
            result[path] = raw[offset:offset + length]
        offset += length
    return result


def encode_inventory(parts):
    """Advertise a bounded set of content identities without carrying the proofs."""
    fields = tuple(bytes.fromhex(sha256(part)) if part else bytes(32) for part in parts)
    present = sum(1 << index for index, part in enumerate(parts) if part)
    return INVENTORY.pack(present, *fields)


def decode_inventory(raw, height):
    if len(raw) != INVENTORY.size:
        raise LedgerError("component inventory has an invalid size")
    present, *digests = INVENTORY.unpack(raw)
    if present & ~0b111 or any(digest != bytes(32) for index, digest in enumerate(digests)
                              if not present & (1 << index)):
        raise LedgerError("component inventory has invalid presence flags")
    return {path: '"' + digest.hex() + '"' for index, (path, digest) in
            enumerate(zip(poll_routes(height), digests, strict=True)) if present & (1 << index)}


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
        poll = POLL_PATH.fullmatch(self.path)
        inventory = INVENTORY_PATH.fullmatch(self.path)
        page = PAGE_PATH.fullmatch(self.path)
        page_batch = PAGE_BATCH_PATH.fullmatch(self.path)
        seal = SEAL_PATH.fullmatch(self.path)
        if not (poll or inventory or page or page_batch or seal or self.path in (PROGRESS_PATH, "/transfer-intake")):
            return super().do_GET()
        reader = getattr(self.server, "component_read", None)
        try:
            if page_batch:
                identities = page_batch[1].split(",")
                if reader is None or len(set(identities)) != len(identities):
                    return self._reply(404)
                parts = []
                for identity in identities:
                    path = "/proof-page/" + identity
                    body = reader(path, PAGE_PATH.fullmatch(path), None) or b""
                    if len(body) > proofs.PAGE_BYTES:
                        return self._reply(404)
                    parts.extend((PAGE_LENGTH.pack(len(body)), body))
                return self._reply(200, b"".join(parts), PAGE_TYPE)
            if poll or inventory:
                feature = "component_poll" if poll else "component_inventory"
                if reader is None or not getattr(self.server, feature, False):
                    return self._reply(404)
                seal_path, intake, progress = poll_routes((poll or inventory)[1])
                parts = (reader(seal_path, None, SEAL_PATH.fullmatch(seal_path)),
                         reader(intake, None, None), reader(progress, None, None))
                if inventory:
                    return self._reply(200, encode_inventory(parts), PAGE_TYPE)
                retained = []
                for name, part in zip(POLL_TAGS, parts, strict=True):
                    known = self.headers.get_all(name)
                    if part and not (known and known == [tag_for(part)]):
                        retained.append(part)
                    else:
                        retained.append(b"")
                body = encode_poll(retained)
                return self._reply(200, body, PAGE_TYPE)
            body = reader(self.path, page, seal) if reader is not None else None
        except (OSError, ValueError):
            body = None
        if body is None:
            return self._reply(404)
        tag = None if page else tag_for(body)
        match = self.headers.get_all("If-Match")
        if match is not None and match != [tag]:
            return self._reply(412)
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

    def __init__(self, root, *, capacity=CACHE_PAGES, shared_certified=None):
        self.root = directory(root)
        self.shared_certified = shared_certified
        self.shared_hits = 0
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

    def clear(self):
        self._trim(0)

    def read(self, identity, size):
        path = self.entries.get(identity)
        if path is not None:
            try:
                raw = read_bounded(path, size)
                if len(raw) == size and sha256(raw) == identity:
                    self.entries.move_to_end(identity)
                    return raw
            except (OSError, ValueError):
                pass
            self.entries.pop(identity)
            path.unlink(missing_ok=True)
        if self.shared_certified is not None and proofs.PART_ID.fullmatch(identity):
            try:
                raw = read_bounded(self.shared_certified / (identity + ".bin"), size)
                if len(raw) == size and sha256(raw) == identity:
                    self.shared_hits += 1
                    return raw
            except (OSError, ValueError):
                pass
        return None

    def store(self, identity, raw):
        if not 0 < len(raw) <= proofs.PAGE_BYTES or sha256(raw) != identity:
            raise LedgerError("remote native proof page failed its content identity")
        if self.read(identity, len(raw)) is None:
            self._trim(self.capacity - 1)
            retain_bytes(self.root, raw)
            self.entries[identity] = self.root / (identity + ".bin")


class SharedPageCache:
    """An optional cache of public, independently authenticated bytes, never a durable store."""

    def __init__(self, root):
        self.root = directory(root)
        self.shared_hits = 0

    def _seal_slot(self, scope):
        # Size the ring by height to cover a contiguous catch-up window.
        # A collision (including across chains) only evicts a hint.
        key = bytes.fromhex(sha256(canonical(scope)))
        return self.root / f"seal-{scope['height'] % SHARED_SEAL_SLOTS:03x}.bin", key

    def announce(self, scope, manifest):
        """Point to a durably retained public seal. Never copy keys or state."""
        slot, key = self._seal_slot(scope)
        # The existing nonblocking cache lock also bounds in-flight writes.
        # A busy or damaged cache cannot interrupt durable installation.
        with suppress(OSError, ValueError), private_lock(self.root / "writer.lock"):
            raw = read_bounded(manifest, MAX_BYTES + 1)
            staging = self.root / "writer.tmp"
            staging.unlink(missing_ok=True)
            with staging.open("xb") as output:
                output.write(key + bytes.fromhex(sha256(raw)))
            replace(staging, slot)

    def candidate(self, scope, pool):
        """Return untrusted bytes for native verification, or fall back to peers."""
        slot, key = self._seal_slot(scope)
        try:
            hint = read_bounded(slot, 64)
            if len(hint) != 64 or hint[:32] != key:
                return None
            identity = hint[32:].hex()
            raw = read_bounded(pool / "manifests" / (identity + ".bin"), MAX_BYTES + 1)
            if not raw.endswith(b"\n") or sha256(raw) != identity:
                return None
            # parse_manifest checks chain, parent, height, epoch and roster
            # before any page read. Reconstruct checks each page commitment.
            packet = proofs.reconstruct(raw[:-1], lambda name, size: proofs.read_page(pool, name, size),
                                        "seal", scope)
            return packet["seal"]
        except (OSError, ValueError, TypeError, KeyError):
            return None

    def slot(self, identity):
        if not proofs.PART_ID.fullmatch(identity):
            raise LedgerError("invalid shared TEST proof page identity")
        return self.root / f"{int(identity[:4], 16) % SHARED_CACHE_SLOTS:03x}.bin"

    def read(self, identity, size):
        if not 0 < size <= proofs.PAGE_BYTES:
            return None
        with suppress(OSError, ValueError):
            raw = read_bounded(self.slot(identity), size)
            if len(raw) == size and sha256(raw) == identity:
                self.shared_hits += 1
                return raw
        return None

    def store(self, identity, raw):
        if not 0 < len(raw) <= proofs.PAGE_BYTES or sha256(raw) != identity:
            raise LedgerError("remote native proof page failed its content identity")
        if self.read(identity, len(raw)) is not None:
            return
        # Readers can continue across a replacement or eviction. Cache I/O
        # errors must not prevent directly verifying a peer's supplied bytes.
        with suppress(OSError, AlreadyLocked), private_lock(self.root / "writer.lock"):
            if self.read(identity, len(raw)) is None:
                staging = self.root / "writer.tmp"
                staging.unlink(missing_ok=True)
                with staging.open("xb") as output:
                    output.write(raw)
                replace(staging, self.slot(identity))


class ComponentPull:
    def __init__(self, client, cache, *, batch_pages=False, seal_cache=None):
        self.context = client.context
        self.cache = cache
        self.seal_cache = cache if seal_cache is None else seal_cache
        self.batch_pages = batch_pages
        self.seen = {}
        self.seen_inventory_content = OrderedDict()
        self.lock = Lock()
        self.metrics = dict(requests=0, bodies=0, body_bytes=0, unchanged=0, rejected=0, cache_hits=0,
                            bundled_polls=0, inventory_reads=0, inventory_duplicates=0,
                            page_batch_reads=0, pages_from_batches=0)

    def count(self, **values):
        with self.lock:
            for name, value in values.items():
                self.metrics[name] += value

    def read(self, endpoint, path, limit, media, expected_tag=None, *, poll_tags=(), inventory_tag=None):
        connection = ComponentConnection(endpoint, self.context)
        headers = {"Accept": media}
        headers.update(poll_tags)
        if expected_tag is not None:
            headers["If-None-Match"] = expected_tag
        if inventory_tag is not None:
            headers["If-Match"] = inventory_tag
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
                        (len(tags) != 1 or not TAG.fullmatch(tags[0]) or tags[0] != tag_for(body)
                         or inventory_tag is not None and tags[0] != inventory_tag)):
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

    def inventory(self, endpoint, height):
        self.count(inventory_reads=1)
        raw, _ = self.read(endpoint, f"/proof-inventory/{height}", INVENTORY.size, PAGE_TYPE)
        if raw is None:
            return None
        try:
            return decode_inventory(raw, height)
        except LedgerError:
            self.count(rejected=1)
            return None

    def read_announced(self, endpoint, route, tag):
        if tag is None:
            return None, None
        if (route, tag) in self.seen_inventory_content:
            self.count(inventory_duplicates=1)
            return None, None
        return self.read(endpoint, route, MAX_BYTES, MANIFEST_TYPE, inventory_tag=tag)

    def remember_announced(self, route, tag):
        self.seen_inventory_content[route, tag] = True
        if len(self.seen_inventory_content) > 256:
            self.seen_inventory_content.popitem(last=False)

    def poll_view(self, endpoint, height):
        self.count(bundled_polls=1)
        routes = poll_routes(height)
        tags = [(name, tag) for name, path in zip(POLL_TAGS, routes, strict=True)
                if (tag := self.seen.get((endpoint, path))) is not None]
        raw, _ = self.read(endpoint, f"/proof-poll/{height}", POLL_LIMIT, PAGE_TYPE, poll_tags=tags)
        if raw is None:
            return None
        try:
            return decode_poll(raw, height)
        except LedgerError:
            self.count(rejected=1)
            return None

    def view_reading(self, endpoint, path, view):
        raw = view.get(path)
        if raw is not None:
            tag = tag_for(raw)
            if self.seen.get((endpoint, path)) != tag:
                return raw, tag
            self.count(unchanged=1)
        return None, None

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

    def read_page_batch(self, endpoint, expected):
        path = "/proof-pages/" + ",".join(expected)
        limit = len(expected) * PAGE_LENGTH.size + sum(expected.values())
        self.count(page_batch_reads=1)
        raw, _ = self.read(endpoint, path, limit, PAGE_TYPE)
        if raw is None:
            return {}
        verified, offset = {}, 0
        for identity, size in expected.items():
            if offset + PAGE_LENGTH.size > len(raw):
                return {}
            length, = PAGE_LENGTH.unpack_from(raw, offset)
            offset += PAGE_LENGTH.size
            if length not in (0, size) or offset + length > len(raw):
                return {}
            if length:
                content = raw[offset:offset + length]
                if sha256(content) != identity:
                    return {}
                verified[identity] = content
                offset += length
        if offset != len(raw):
            return {}
        self.count(pages_from_batches=len(verified))
        return verified

    def prefetch_pages(self, endpoint, parts, fallback, cache):
        available, missing = {}, {}
        for part in parts:
            identity, size = part["id"], part["pairs"] * proofs.PAIR_BYTES
            page = cache.read(identity, size)
            if page is None:
                missing[identity] = size
            else:
                self.count(cache_hits=1)
                available[identity] = page
        for group in batched(missing, PAGE_BATCH_SIZE):
            if len(group) < 2:
                break
            downloaded = self.read_page_batch(endpoint, {identity: missing[identity] for identity in group})
            for identity, page in downloaded.items():
                cache.store(identity, page)
            available.update(downloaded)

        def read(identity, size):
            return available[identity] if identity in available else fallback(identity, size)

        return read

    def packet(self, endpoint, scope, kind, *, alternate=None, reading=None):
        raw, tag = self.discovery(endpoint, scope, kind) if reading is None else reading
        if raw is None:
            return None
        cache = self.seal_cache if kind == "seal" else self.cache

        def page(identity, size):
            retained = cache.read(identity, size)
            if retained is not None:
                self.count(cache_hits=1)
                return retained
            for source in (endpoint, alternate) if alternate is not None else (endpoint,):
                content, _ = self.read(source, f"/proof-page/{identity}", size, PAGE_TYPE)
                if content is not None and len(content) == size and sha256(content) == identity:
                    cache.store(identity, content)
                    return content
            raise IncompleteProof("remote native proof is incomplete")

        value = proofs.reconstruct(raw, page, kind, scope,
                                   prefetch=(lambda parts, fallback: self.prefetch_pages(endpoint, parts, fallback, cache))
                                   if self.batch_pages else None)
        if kind == "progress":
            self.seen[endpoint, PROGRESS_PATH] = tag
        return value
