"""Keyless TEST archive service. The only published objects are public protocol records."""
import asyncio
from contextlib import contextmanager
from dataclasses import dataclass
from hashlib import sha256
from ipaddress import ip_address
import os
import re
import shutil
import socket
import sqlite3
import ssl
import stat
import time

from cryptography import x509
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.serialization import Encoding

from cryptogenesis import history
from cryptogenesis.codec import MAX_BYTES, canonical
from qualification.internet.observer import read
from qualification.internet.routebook import Routebook
from qualification.internet.routes import check, require
from qualification.internet.stream import Stream

MIB = 1 << 20


class CapacityHold(RuntimeError):
    pass


class LocalRoute(ValueError):
    pass


class LocalFilter:
    """Do not count a reply from the observer's own TLS endpoint as an upstream observation."""

    def __init__(self, transport, tls, seen):
        self.io, self.tls, self.seen = transport, tls, seen
        self.profile, self.lab, self.budget = transport.profile, transport.lab, transport.budget

    async def get(self, row, name):
        if row["body"]["tls"] == self.tls:
            raise LocalRoute()
        value = await self.io.get(row, name)
        self.seen.add(row["body"]["tls"])
        return value


class UpstreamBook(Routebook):
    tls = None

    async def refresh(self, io, seeds, retained, conflict):
        self.reachable = set()
        book, conflict, rows, errors = await super().refresh(LocalFilter(io, self.tls, self.reachable),
                                                             seeds, retained, conflict)
        return (book, conflict, [x for x in rows if x["body"]["tls"] != self.tls],
                [e for e in errors if e != "LocalRoute"])


def private_file(path):
    mode = path.lstat()
    require(stat.S_ISREG(mode.st_mode) and mode.st_nlink == 1 and mode.st_uid == os.geteuid()
            and not mode.st_mode & 0o077, "private owner-only file required")


def database(path):
    if path.exists() or path.is_symlink():
        private_file(path)
    db = sqlite3.connect(path, timeout=2)
    db.execute("PRAGMA trusted_schema=OFF")
    db.execute("PRAGMA synchronous=FULL")
    return db


@dataclass(frozen=True)
class Limits:
    floor: int = 128 * MIB
    capacity: int | None = None
    in_hour: int | None = None
    out_hour: int | None = None

    def check_disk(self, home, db=None):
        free = shutil.disk_usage(home).free
        # Leave room for an in-flight protocol object, its journal and catalog changes.
        if free < self.floor + 6 * MAX_BYTES:
            raise CapacityHold("disk reserve")
        if self.capacity is not None and db is not None:
            size = db.execute("PRAGMA page_size").fetchone()[0]
            pages = self.capacity // size
            if pages < 1 or db.execute("PRAGMA page_count").fetchone()[0] > pages:
                raise CapacityHold("observer capacity")
            if db.execute(f"PRAGMA max_page_count={pages}").fetchone()[0] > pages:
                raise CapacityHold("observer capacity")
        return free


class Meter:
    """Optional UTC-hour caps on reserved HTTP body bytes. A crash leaves its reservation spent."""

    def __init__(self, db, limits):
        self.db, self.limits = db, limits
        db.execute("CREATE TABLE IF NOT EXISTS usage (slot INTEGER PRIMARY KEY, hour INTEGER, rx INTEGER, tx INTEGER)")
        with db:
            db.execute("INSERT OR IGNORE INTO usage VALUES (1,0,0,0)")

    @contextmanager
    def _hour(self):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            now = int(time.time()) // 3600
            hour, rx, tx = self.db.execute("SELECT hour,rx,tx FROM usage WHERE slot=1").fetchone()
            if now < hour:
                raise CapacityHold("clock moved back")
            yield now, rx if now == hour else 0, tx if now == hour else 0

    def reserve(self, direction, size):
        require(direction in ("rx", "tx") and size > 0, "meter request")
        cap = self.limits.in_hour if direction == "rx" else self.limits.out_hour
        if cap is None:
            return None, size
        with self._hour() as (hour, rx, tx):
            left = cap - (rx if direction == "rx" else tx)
            if left <= 0 or (direction == "tx" and size > left):
                raise CapacityHold("hourly body budget")
            size = min(size, left)
            self.db.execute("UPDATE usage SET hour=?,rx=?,tx=? WHERE slot=1",
                            (hour, rx + (size if direction == "rx" else 0), tx + (size if direction == "tx" else 0)))
        return hour, size

    def settle(self, hour, reserved, used):
        require(0 <= used <= reserved, "body budget mismatch")
        if hour is None:
            return
        with self._hour() as (now, rx, _):
            if hour == now:
                require(rx >= reserved, "lost reservation")
                self.db.execute("UPDATE usage SET rx=? WHERE slot=1", (rx - reserved + used,))


class Replica(Stream):
    """Extend #459 without replacing the native ledger, receipt logic or checkpoint checks."""

    def __init__(self, db, settings, pin, home, limits, tls):
        self.home, self.limits = home, limits
        self.sources = set()
        limits.check_disk(home, db)
        db.execute("CREATE TEMP TABLE fingerprints (height INTEGER PRIMARY KEY, sha BLOB NOT NULL)")
        super().__init__(db, settings, pin)
        require(self.book is not None, "dual-family catalog required")
        self.book = UpstreamBook(self.config, self.backend)
        self.book.tls = tls

    async def _peer(self, peer, io, receipt, remaining):
        before = self.reader.ledger.height
        value = await super()._peer(peer, io, receipt, remaining)
        if value is not None or self.reader.ledger.height > before:
            self.sources.add(peer["body"]["tls"])
        return value

    def _advance(self, h, data):
        super()._advance(h, data)
        self.db.execute("INSERT OR REPLACE INTO fingerprints VALUES (?,?)",
                        (h, sha256(canonical(data)).digest()))

    def _commit(self, peer, io, head, anchor, data):
        self.limits.check_disk(self.home, self.db)
        return super()._commit(peer, io, head, anchor, data)


@dataclass(frozen=True)
class Endpoint:
    host: str
    port: int
    advertised: str
    public_port: int
    tls: str
    context: ssl.SSLContext
    expiry: int

    @classmethod
    def open(cls, host, port, certificate, key, *, lab=False, advertised=None):
        bound = ip_address(host)
        public = ip_address(advertised or host)
        require(str(bound) == host and "%" not in host and not bound.is_multicast and 0 < port <= 65535,
                "literal bind address and port")
        require((lab and bound.is_loopback and public == bound) or
                (not lab and public.is_global and not public.is_multicast and not public.is_reserved),
                "endpoint scope")
        private_file(key)
        leaf = x509.load_pem_x509_certificate(certificate.read_bytes())
        digest = sha256(leaf.public_bytes(Encoding.DER)).hexdigest()
        expiry = int(leaf.not_valid_after_utc.timestamp())
        require(leaf.not_valid_before_utc.timestamp() <= time.time() < expiry, "TLS validity")
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version = ssl.TLSVersion.TLSv1_3
        context.load_cert_chain(certificate, keyfile=key, password=lambda: b"")
        return cls(host, port, str(public), port if lab else 443, digest, context, expiry)


class Publication:
    """Read from the authenticated SQLite snapshot only. Never map a URL to the filesystem."""

    def __init__(self, stream, endpoint, lab):
        self.stream, self.endpoint, self.lab = stream, endpoint, lab
        self.generation = self.head = self.catalog = self.route = None
        self.until = 0

    def refresh(self):
        self.head = self.catalog = self.route = None
        self.generation = None
        self.until = 0
        s, e = self.stream, self.endpoint
        if s.reader is None:
            return
        with s._write():
            book = read(s.db, "catalog")
            if not book:
                return
            body = s.book.verify(book, self.lab)
            if body["generation"] <= read(s.db, "route_conflict", 0):
                return
            matches = [x for x in body["contacts"] if x["body"]["tls"] == e.tls
                       and x["body"]["address"] == e.advertised and x["body"]["port"] == e.public_port
                       and x["body"]["role"] in ("relay", "archive")]
            if len(matches) != 1:
                return
            self.route, self.catalog = matches[0], book
            self.generation = body["generation"]
            head, bundle = read(s.db, "head"), read(s.db, "bundle")
            if not head or s.reader.ledger.height != head["height"]:
                return
            p = s.profile
            anchor, _ = history.authenticate(p["witness_policy"], p["witness_pin"], bundle,
                                             at_unix=int(time.time()), minimum_height=p["minimum_height"],
                                             previous=s.floor, backend=s.backend)
            s._match_anchor(anchor)
            s._match(head["height"], head["tip"], head["state"])
            self.head = dict(height=head["height"], tip=head["tip"], checkpoint=bundle)
            self.until = min(e.expiry, body["expires"], bundle["statement"]["valid_until"])

    def ready(self):
        now = time.time()
        return bool(self.head and self.stream.reader and self.catalog["body"]["issued"] <= now < self.until
                    and self.head["checkpoint"]["statement"]["issued_at"] <= now)

    def response(self, name):
        s = self.stream
        require(s.reader is not None and self.route and time.time() < self.endpoint.expiry, "inactive")
        with s._write():
            require(read(s.db, "catalog") == self.catalog and read(s.db, "route_conflict", 0) < self.generation,
                    "changed catalog")
            s.book.current(self.catalog, self.route)
            check(self.route, s.config["pin"], self.lab)
            if name == "routes":
                return canonical(self.catalog)
            require(self.ready() and read(s.db, "bundle") == self.head["checkpoint"] and
                    s.reader.ledger.height == self.head["height"] and s.reader.ledger.tip == self.head["tip"],
                    "witness or head changed")
            if name == "head":
                return canonical(self.head)
            match = re.fullmatch(r"seals/([0-9]{8,19})", name)
            require(match, "unknown object")
            h = int(match[1])
            require(1 <= h <= self.head["height"] and match[1] == f"{h:08d}", "unpublished height")
            raw, expected = s.db.execute("SELECT value,sha FROM seals JOIN fingerprints USING(height) "
                                         "WHERE height=?", (h,)).fetchone()
            require(0 < len(raw) <= MAX_BYTES and sha256(raw).digest() == expected, "changed native seal")
            return raw


def object_name(header):
    first, *fields = header[:-4].split(b"\r\n")
    match = re.fullmatch(rb"GET /omega/(routes|head|seals/[0-9]{8,19})\.json HTTP/1\.[01]", first)
    require(header.endswith(b"\r\n\r\n") and match and len(header) <= 8192, "public object request")
    require(all(re.fullmatch(rb"[A-Za-z0-9-]+:[\x20-\x7e]*", field)
                and field.lower().split(b":", 1)[0] not in
                (b"content-length", b"transfer-encoding", b"upgrade", b"expect") for field in fields),
            "bodyless request")
    return match[1].decode("ascii")


class Server:
    """Bound concurrency before TLS negotiation, one exact object per connection."""

    def __init__(self, publication, meter, connections, timeout):
        self.publication, self.meter = publication, meter
        self.slots = asyncio.Semaphore(connections)
        self.timeout = timeout
        self.sent = self.objects = self.refused = 0
        self.clients = set()
        self.listener = None
        self.accepting = None
        self.backlog = connections

    async def start(self):
        e = self.publication.endpoint
        family = socket.AF_INET6 if ip_address(e.host).version == 6 else socket.AF_INET
        self.listener = sock = socket.socket(family)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        if family == socket.AF_INET6:
            sock.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
        sock.bind((e.host, e.port))
        sock.listen(self.backlog)
        sock.setblocking(False)
        self.accepting = asyncio.create_task(self._accept())

    async def _accept(self):
        while True:
            await self.slots.acquire()
            try:
                conn, _ = await asyncio.get_running_loop().sock_accept(self.listener)
            except OSError:
                self.slots.release()
                await asyncio.sleep(1)
                continue
            task = asyncio.create_task(self._client(conn))
            self.clients.add(task)
            task.add_done_callback(self.clients.discard)

    async def close(self):
        if self.accepting:
            self.accepting.cancel()
            await asyncio.gather(self.accepting, return_exceptions=True)
        if self.listener:
            self.listener.close()
        for task in self.clients:
            task.cancel()
        await asyncio.gather(*self.clients, return_exceptions=True)

    async def _client(self, conn):
        transport = None
        try:
            async with asyncio.timeout(self.timeout):
                loop = asyncio.get_running_loop()
                reader = asyncio.StreamReader(limit=8192)
                protocol = asyncio.StreamReaderProtocol(reader)
                transport, _ = await loop.connect_accepted_socket(
                    lambda: protocol, conn, ssl=self.publication.endpoint.context,
                    ssl_handshake_timeout=self.timeout, ssl_shutdown_timeout=1)
                writer = asyncio.StreamWriter(transport, protocol, reader, loop)
                try:
                    raw = self.publication.response(object_name(await reader.readuntil(b"\r\n\r\n")))
                    self.meter.reserve("tx", len(raw))
                except (ValueError, TypeError, KeyError, InvalidSignature, sqlite3.Error, CapacityHold,
                        asyncio.IncompleteReadError, asyncio.LimitOverrunError):
                    self.refused += 1
                    writer.write(b"HTTP/1.1 404 Unavailable\r\nConnection: close\r\nContent-Length: 0\r\n\r\n")
                else:
                    writer.write(("HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nConnection: close\r\n"
                                  f"Cache-Control: no-store\r\nContent-Length: {len(raw)}\r\n\r\n").encode("ascii"))
                    writer.write(raw)
                    self.sent += len(raw)
                    self.objects += 1
                await writer.drain()
                writer.close()
                await writer.wait_closed()
        except (OSError, TimeoutError, ConnectionError):
            pass
        finally:
            if transport:
                transport.abort()
            else:
                conn.close()
            self.slots.release()
