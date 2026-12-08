"""Mutually authenticated, bounded reads for native peer messages."""

from contextlib import suppress
from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import sha256
from http.client import HTTPConnection, HTTPException, HTTPResponse
from http.server import ThreadingHTTPServer
from ipaddress import ip_address
import os
from pathlib import Path
import re
from socket import SHUT_RDWR
import ssl
import stat
from threading import BoundedSemaphore, Timer
from time import monotonic
from types import MappingProxyType

from . import peer_wire
from .codec import MAX_BYTES, loads
from .ledger import EXPANDED_TEST_ROUND_BYTES, _identifier
from .research_storage import read_bounded


FINGERPRINT = re.compile(r"[0-9a-f]{64}")
CHAIN_ID = re.compile(r"[0-9a-f]{96}:[0-9a-f]{96}")
DNS_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
READ_PATH = re.compile(r"/(?:[a-z0-9_-]+/){0,3}[a-z0-9_-]+")
CONNECTION_BUDGET = 1.0
MAX_ACTIVE = 12


def _dns(name):
    return (type(name) is str and 0 < len(name) <= 253
            and all(DNS_LABEL.fullmatch(label) for label in name.split(".")))


def _address(address):
    if type(address) is not str or "%" in address:
        return None
    try:
        parsed = ip_address(address)
    except ValueError:
        return None
    return getattr(parsed, "ipv4_mapped", None) or parsed


def _pinned(pin):
    return type(pin) is str and FINGERPRINT.fullmatch(pin) is not None


@dataclass(frozen=True)
class Endpoint:
    address: str
    port: int
    name: str
    pin: str
    alternate_pins: tuple[str, ...] = ()

    def __post_init__(self):
        if (_address(self.address) is None or type(self.port) is not int or not 1 <= self.port <= 65535
                or not _dns(self.name) or not _pinned(self.pin) or type(self.alternate_pins) is not tuple
                or len(self.alternate_pins) > 1
                or any(not _pinned(pin) or pin == self.pin for pin in self.alternate_pins)):
            raise ValueError("peer endpoint needs a numeric address, port, DNS name and leaf pin")

    def pins(self):
        return (self.pin, *self.alternate_pins)


@dataclass(frozen=True)
class Credentials:
    ca: Path
    certificate: Path
    key: Path
    ca_pem: str | None = None

    def context(self, *, server):
        key = Path(self.key)
        info = key.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077 or info.st_uid != os.geteuid():
            raise ValueError("TLS leaf key must be a regular private file")
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER if server else ssl.PROTOCOL_TLS_CLIENT)
        context.minimum_version = ssl.TLSVersion.TLSv1_3
        context.verify_mode = ssl.CERT_REQUIRED
        if self.ca_pem is None:
            context.load_verify_locations(cafile=self.ca)
        else:
            context.load_verify_locations(cadata=self.ca_pem)
        context.load_cert_chain(self.certificate, keyfile=key)
        if server:
            context.num_tickets = 0
        else:
            context.hostname_checks_common_name = False
        return context


def certificate_pin(path):
    return sha256(ssl.PEM_cert_to_DER_cert(Path(path).read_text(encoding="ascii"))).hexdigest()


def _remote_pin(connection):
    certificate = connection.getpeercert(binary_form=True)
    if not certificate:
        raise ssl.SSLError("TLS peer did not present a certificate")
    return sha256(certificate).hexdigest()


def _deadline(connection, remaining):
    if remaining <= 0:
        raise TimeoutError("peer exchange deadline expired")

    def interrupt():
        with suppress(OSError):
            connection.shutdown(SHUT_RDWR)

    timer = Timer(remaining, interrupt)
    timer.daemon = True
    timer.start()
    return timer


class _Connection(HTTPConnection):
    default_port = 443

    def __init__(self, endpoint, context):
        super().__init__(endpoint.address, endpoint.port, timeout=CONNECTION_BUDGET)
        self.endpoint, self.context = endpoint, context
        self.timer = None

    def connect(self):
        started = monotonic()
        super().connect()
        self.sock = self.context.wrap_socket(self.sock, server_hostname=self.endpoint.name,
                                             do_handshake_on_connect=False)
        self.timer = _deadline(self.sock, CONNECTION_BUDGET - (monotonic() - started))
        self.sock.do_handshake()
        if _remote_pin(self.sock) not in self.endpoint.pins():
            raise ssl.SSLError("server leaf differs from the configured peer pin")

    def finish(self):
        if self.timer is not None:
            self.timer.cancel()
        self.close()


class PeerClient:
    def __init__(self, credentials):
        self.context = credentials.context(server=False)
        self._credentials = credentials
        self.framed_context = None

    def enable_framed(self):
        if self.framed_context is None:
            ctx = self._credentials.context(server=False)
            ctx.set_alpn_protocols([peer_wire.ALPN])
            self.framed_context = ctx

    def fetch_framed(self, endpoint, path, pin):
        if self.framed_context is None or type(path) is not str or len(path) > 100 or not READ_PATH.fullmatch(path):
            raise ValueError("invalid framed peer read")
        connection = _Connection(endpoint, self.framed_context)
        try:
            connection.connect()
            return peer_wire.client_read(connection.sock, pin, path)
        except (OSError, ValueError):
            return None
        finally:
            connection.finish()

    def fetch(self, endpoint, path, *, round_budget=MAX_BYTES):
        if type(path) is not str or len(path) > 100 or not READ_PATH.fullmatch(path):
            raise ValueError("invalid peer read path")
        if round_budget not in (MAX_BYTES, EXPANDED_TEST_ROUND_BYTES):
            raise ValueError("unknown round frame budget")
        maximum = (round_budget if path == "/round-sync" or path.startswith("/certified/") else MAX_BYTES)
        connection = _Connection(endpoint, self.context)
        try:
            connection.request("GET", path, headers={"Accept": "application/json"})
            with HTTPResponse(connection.sock, method="GET") as response:
                response.begin()
                if response.status != 200 or response.chunked or response.getheader("Content-Type") != "application/json":
                    return None
                lengths = response.headers.get_all("Content-Length", failobj=[])
                if len(lengths) != 1 or not re.fullmatch(r"[0-9]{1,8}", lengths[0]):
                    return None
                size = int(lengths[0])
                if not 1 <= size <= maximum:
                    return None
                data = response.read(size)
                return loads(data, max_bytes=maximum) if len(data) == size else None
        except (OSError, HTTPException, ValueError):
            return None
        finally:
            connection.finish()


@dataclass(frozen=True)
class Topology:
    endpoints: Mapping[str, Endpoint]
    observer_pins: tuple

    def allowed_clients(self):
        return tuple(pin for endpoint in self.endpoints.values() for pin in endpoint.pins()) + self.observer_pins

    def credentials_for(self, identity, ca, certificate, key, *, ca_pem=None):
        endpoint = self.endpoints.get(identity)
        if endpoint is None or certificate_pin(certificate) not in endpoint.pins():
            raise ValueError("local TLS certificate does not match its pinned peer identity")
        return Credentials(ca, certificate, key, ca_pem)


def read_topology(path, expected_sha256, chain_id):
    """Accept an independently pinned topology for this exact genesis."""
    return _read_topology(path, expected_sha256, chain_id, "cryptogenesis.peer-topology.v1", 32)


def read_component_topology(path, expected_sha256, chain_id):
    """Accept a versioned topology for the isolated proof-component TEST operator."""
    from .ledger import COMPONENT_TEST_LIMIT

    return _read_topology(path, expected_sha256, chain_id, "cryptogenesis.component-test-topology.v1",
                          COMPONENT_TEST_LIMIT)


def _read_topology(path, expected_sha256, chain_id, version, limit):
    source = read_bounded(path, 128 * 1024)
    if not _pinned(expected_sha256) or sha256(source).hexdigest() != expected_sha256:
        raise ValueError("peer topology differs from its independent SHA-256 pin")
    config = loads(source)
    if (type(config) is not dict or config.keys() != {"format", "chain_id", "peers", "observer_pins"}
            or config["format"] != version
            or type(chain_id) is not str or not CHAIN_ID.fullmatch(chain_id) or config["chain_id"] != chain_id):
        raise ValueError("peer topology is outside the trusted chain and configuration format")
    peers = config["peers"]
    if type(peers) is not dict or not 1 <= len(peers) <= limit:
        raise ValueError(f"peer topology must enumerate between one and {limit} roles")
    endpoints = {}
    for identity, entry in peers.items():
        _identifier(identity, "configured peer")
        if type(entry) is not dict or entry.keys() != {"address", "port", "name", "pin"}:
            raise ValueError("invalid peer topology endpoint")
        endpoints[identity] = Endpoint(**entry)
    public_keys = [endpoint.pin for endpoint in endpoints.values()]
    if len(set(public_keys)) != len(public_keys) or len({
        (_address(endpoint.address), endpoint.port) for endpoint in endpoints.values()
    }) != len(endpoints):
        raise ValueError("peer identities must have distinct leaves and endpoint addresses")
    observers = config["observer_pins"]
    if (type(observers) is not list or len(observers) > 32 or not all(_pinned(pin) for pin in observers)
            or len(set(observers)) != len(observers) or set(observers).intersection(public_keys)):
        raise ValueError("observer leaves must be distinct from enrolled peers")
    return Topology(MappingProxyType(endpoints), tuple(observers))


class PeerTLSServer(ThreadingHTTPServer):
    """Authenticate and pin clients before starting an HTTP request handler."""

    daemon_threads = True

    def __init__(self, reservation, handler, credentials, allowed_clients):
        pins = frozenset(allowed_clients)
        if not pins or not all(_pinned(pin) for pin in pins):
            raise ValueError("peer server requires explicit allowed client leaves")
        self.context = credentials.context(server=True)
        self.allowed_clients = pins
        self.wire_pin = None
        self.framed_reads = 0
        self._slots = BoundedSemaphore(MAX_ACTIVE)
        super().__init__(reservation.getsockname(), handler, bind_and_activate=False)
        self.socket.close()
        self.socket = reservation
        self.server_activate()

    def enable_framed(self, current_pin, lookup):
        self.context.set_alpn_protocols([peer_wire.ALPN, "http/1.1"])
        self.wire_lookup = lookup
        self.wire_pin = current_pin

    def process_request(self, request, address):
        if not self._slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, address)
        except BaseException:
            self._slots.release()
            raise

    def process_request_thread(self, request, address):
        connection = request
        timer = None
        try:
            request.settimeout(CONNECTION_BUDGET)
            connection = self.context.wrap_socket(request, server_side=True, do_handshake_on_connect=False)
            timer = _deadline(connection, CONNECTION_BUDGET)
            connection.do_handshake()
            if _remote_pin(connection) in self.allowed_clients:
                if connection.selected_alpn_protocol() == peer_wire.ALPN and self.wire_pin is not None:
                    try:
                        if peer_wire.serve(connection, self.wire_pin(), self.wire_lookup):
                            self.framed_reads += 1
                    except ValueError:
                        pass
                else:
                    self.finish_request(connection, address)
        except OSError:
            pass
        except Exception:
            self.handle_error(connection, address)
        finally:
            if timer is not None:
                timer.cancel()
            self.shutdown_request(connection)
            self._slots.release()
