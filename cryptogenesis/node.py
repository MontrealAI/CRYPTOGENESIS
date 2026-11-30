"""Loopback HTTP node for the fixed-leader GENESIS testnet."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import logging
import os
from pathlib import Path
import re
import sqlite3
import threading
from urllib import request

from . import codec, crypto
from .consensus import ConsensusError, Protocol, PROPOSAL, VOTE

MAX_REQUEST = 256 * 1024
SYNC_BATCH = 8
MAX_RESPONSE = MAX_REQUEST * (SYNC_BATCH + 1)
PEER_TIMEOUT = 2
REQUEST_TIMEOUT = 10
LOGGER = logging.getLogger(__name__)


class RequestFailure(ValueError):
    """An HTTP request could not complete."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


class NoRedirects(request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def exchange(url, route, payload=None):
    opener = request.build_opener(request.ProxyHandler({}), NoRedirects())
    body = None if payload is None else codec.canonical(payload)
    req = request.Request(url + route, data=body, headers={"Content-Type": "application/json"})
    with opener.open(req, timeout=PEER_TIMEOUT) as response:
        raw = response.read(MAX_RESPONSE + 1)
    if len(raw) > MAX_RESPONSE:
        raise ValueError("peer response exceeds size limit")
    return codec.loads(raw)


class Node:
    def __init__(self, genesis, peers, identifier, keys, database, avoid=()):
        self.protocol = Protocol(genesis)
        if identifier not in self.protocol.validators:
            raise ValueError("local ID is absent from genesis")
        if not isinstance(peers, dict) or set(peers) != set(self.protocol.validators):
            raise ValueError("configure one loopback endpoint per genesis validator")

        ports = set()
        for address in peers.values():
            if not isinstance(address, str):
                raise ValueError("peer endpoint must be http://127.0.0.1:PORT")
            match = re.fullmatch(r"http://127\.0\.0\.1:([1-9][0-9]{0,4})", address)
            if not match or int(match[1]) > 65535:
                raise ValueError("peer endpoint must be http://127.0.0.1:PORT")
            port = int(match[1])
            if port in ports:
                raise ValueError("validator endpoints must be distinct")
            ports.add(port)

        if not isinstance(keys, dict):
            raise ValueError("validator keys must be an algorithm-to-PEM object")

        self.port = int(peers[identifier].rsplit(":", 1)[1])
        self.identifier = identifier
        self.keys = keys
        self.avoid = frozenset(avoid)
        self.peers = {name: address for name, address in peers.items() if name != identifier}
        self.access = threading.RLock()
        self.submission = threading.Lock()
        self.db = sqlite3.connect(database, check_same_thread=False, isolation_level=None)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.executescript(
            """
            CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS blocks (
                height INTEGER PRIMARY KEY,
                head TEXT NOT NULL UNIQUE,
                state BLOB NOT NULL,
                certificate BLOB,
                transaction_id TEXT UNIQUE
            );
            CREATE TABLE IF NOT EXISTS locks (
                height INTEGER PRIMARY KEY,
                head TEXT NOT NULL,
                block BLOB NOT NULL
            );
            """
        )
        identity = {"genesis": self.protocol.chain, "validator": identifier}
        with self.write_transaction():
            existing = dict(self.db.execute("SELECT key, value FROM metadata"))
            if not existing:
                self.db.executemany("INSERT INTO metadata VALUES (?, ?)", identity.items())
                self.db.execute(
                    "INSERT INTO blocks VALUES (0, ?, ?, NULL, NULL)",
                    (self.protocol.chain, codec.canonical(self.protocol.initial)),
                )
            elif existing != identity:
                raise ValueError("database genesis or validator identity does not match configuration")
            else:
                self.verify_storage()

    def verify_storage(self):
        """Replay local certificates from pinned genesis before serving or signing."""
        head = self.protocol.chain
        state = self.protocol.initial
        initial_row = self.db.execute(
            "SELECT head, state, certificate, transaction_id FROM blocks WHERE height = 0"
        ).fetchone()
        if initial_row != (head, codec.canonical(state), None, None):
            raise ConsensusError("stored genesis does not match pinned genesis")

        height = 0
        rows = self.db.execute(
            "SELECT height, head, state, certificate, transaction_id "
            "FROM blocks WHERE height > 0 ORDER BY height"
        )
        for stored_height, stored_head, stored_state, raw_certificate, transaction_id in rows:
            height += 1
            certificate = codec.loads(raw_certificate)
            state = self.protocol.validate_certificate(height, head, state, certificate)
            block = certificate["block"]
            head = codec.digest(block)
            expected = (height, head, codec.canonical(state), codec.digest(block["transaction"]))
            if (stored_height, stored_head, stored_state, transaction_id) != expected:
                raise ConsensusError("stored ledger row differs from authenticated replay")

        future_locks = self.db.execute(
            "SELECT height, head, block FROM locks WHERE height > ?", (height,)
        ).fetchall()
        for locked_height, locked_head, raw_block in future_locks:
            block = codec.loads(raw_block)
            self.protocol.check_block(height + 1, head, state, block)
            if locked_height != height + 1 or locked_head != codec.digest(block):
                raise ConsensusError("stored pending vote lock is inconsistent")

    @contextmanager
    def write_transaction(self):
        with self.access:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                yield
                self.db.execute("COMMIT")
            except BaseException:
                self.db.execute("ROLLBACK")
                raise

    @staticmethod
    def public_record(row):
        height, head, state = row
        return {"height": height, "head": head, "state": codec.loads(state)}

    def status(self):
        with self.access:
            row = self.db.execute(
                "SELECT height, head, state FROM blocks ORDER BY height DESC LIMIT 1"
            ).fetchone()
        return self.public_record(row) | {
            "id": self.identifier,
            "leader": self.protocol.leader,
            "quorum": self.protocol.quorum,
        }

    def block_batch(self, after):
        with self.access:
            rows = self.db.execute(
                "SELECT certificate FROM blocks WHERE height > ? ORDER BY height LIMIT ?",
                (after, SYNC_BATCH),
            ).fetchall()
        return [codec.loads(row[0]) for row in rows]

    def pending_block(self, height):
        with self.access:
            row = self.db.execute("SELECT block FROM locks WHERE height = ?", (height,)).fetchone()
        return None if row is None else codec.loads(row[0])

    def lock_block(self, block):
        head = codec.digest(block)
        height = block["height"]
        with self.write_transaction():
            current = self.status()
            if (height, block["parent"]) != (current["height"] + 1, current["head"]):
                raise RequestFailure(409, "proposal parent is no longer current")

            lock = self.db.execute("SELECT head FROM locks WHERE height = ?", (height,)).fetchone()
            if lock is not None and lock[0] != head:
                raise RequestFailure(409, "validator already locked a different block at this height")
            if lock is None:
                self.db.execute(
                    "INSERT INTO locks VALUES (?, ?, ?)",
                    (height, head, codec.canonical(block)),
                )

    def sign(self, domain, block, state, next_state):
        families = [
            family
            for family in self.protocol.signing_families(state, next_state)
            if family in self.keys and family not in self.avoid
        ]
        if len(families) < 2:
            raise RequestFailure(503, "two usable validator key families are required")

        # The durable lock must be committed before a signature leaves the signer.
        self.lock_block(block)
        signatures = crypto.sign(
            self.keys,
            self.protocol.signing_message(domain, self.identifier, block),
            families[:2],
        )
        self.protocol.check_signature(
            domain, self.identifier, state, next_state, block, signatures
        )
        return signatures

    def vote(self, proposal):
        status = self.status()
        state = status["state"]
        next_state = self.protocol.check_proposal(
            status["height"] + 1, status["head"], state, proposal
        )
        return self.sign(VOTE, proposal["block"], state, next_state)

    def commit(self, certificate):
        if not isinstance(certificate, dict) or not isinstance(certificate.get("block"), dict):
            raise ConsensusError("invalid finality certificate envelope")
        block = certificate["block"]
        height = block.get("height")
        if type(height) is not int or not 1 <= height <= codec.MAX_SAFE_INTEGER:
            raise ConsensusError("invalid certificate height")

        head = codec.digest(block)
        with self.write_transaction():
            status = self.status()
            if height <= status["height"]:
                row = self.db.execute(
                    "SELECT height, head, state FROM blocks WHERE height = ?", (height,)
                ).fetchone()
                if row[1] != head:
                    raise RequestFailure(409, "certificate conflicts with finalized history")
                parent, parent_state = self.db.execute(
                    "SELECT head, state FROM blocks WHERE height = ?", (height - 1,)
                ).fetchone()
                self.protocol.validate_certificate(
                    height, parent, codec.loads(parent_state), certificate
                )
                return self.public_record(row)

            state = self.protocol.validate_certificate(
                status["height"] + 1, status["head"], status["state"], certificate
            )
            self.db.execute(
                "INSERT INTO blocks VALUES (?, ?, ?, ?, ?)",
                (
                    height,
                    head,
                    codec.canonical(state),
                    codec.canonical(certificate),
                    codec.digest(block["transaction"]),
                ),
            )
        return {"height": height, "head": head, "state": state}

    def collect_vote(self, validator, proposal, state, next_state):
        try:
            signatures = exchange(self.peers[validator], "/_vote", proposal)
            self.protocol.check_signature(
                VOTE, validator, state, next_state, proposal["block"], signatures
            )
            return validator, signatures
        except (OSError, ValueError, crypto.CryptoError):
            return validator, None

    def announce_commit(self, address, certificate):
        try:
            exchange(address, "/_commit", certificate)
        except (OSError, ValueError):
            # A peer can also recover this certificate using bounded catch-up.
            pass

    def submit(self, transaction):
        if self.identifier != self.protocol.leader:
            raise RequestFailure(409, "submit transactions to the fixed leader")

        with self.submission:
            with self.access:
                row = self.db.execute(
                    "SELECT height, head, state FROM blocks WHERE transaction_id = ?",
                    (codec.digest(transaction),),
                ).fetchone()
            if row is not None:
                return self.public_record(row)

            status = self.status()
            state = status["state"]
            block, next_state = self.protocol.candidate(
                status["height"] + 1, status["head"], state, transaction
            )
            pending = self.pending_block(block["height"])
            if pending is not None:
                if pending["transaction"]["body"] != transaction["body"]:
                    raise RequestFailure(409, "retry the pending transaction before submitting a different one")
                # Re-signing may produce another valid authorization for the same
                # body. Preserve the exact original block and its vote locks.
                next_state = self.protocol.check_block(
                    block["height"], status["head"], state, pending
                )
                block = pending
            proposal = {"block": block, "proposal": self.sign(PROPOSAL, block, state, next_state)}
            votes = {self.identifier: self.vote(proposal)}
            with ThreadPoolExecutor(max_workers=len(self.peers)) as executor:
                requests = [
                    executor.submit(self.collect_vote, validator, proposal, state, next_state)
                    for validator in self.peers
                ]
                for pending in requests:
                    validator, signature = pending.result()
                    if signature is not None:
                        votes[validator] = signature

                quorum = self.protocol.quorum
                if len(votes) < quorum:
                    raise RequestFailure(
                        503, "quorum unavailable; restore peers and retry the same transaction body"
                    )

                # Prefer the leader's vote, then a deterministic peer order.
                selected = sorted(votes, key=lambda name: (name != self.identifier, name))[:quorum]
                certificate = proposal | {"votes": {name: votes[name] for name in selected}}
                finalized = self.commit(certificate)
                for address in self.peers.values():
                    executor.submit(self.announce_commit, address, certificate)
            return finalized

    def synchronize(self, stop):
        while not stop.wait(0.7):
            # Prefer the fixed leader, then another validator holding certificates.
            addresses = sorted(
                self.peers, key=lambda name: (name != self.protocol.leader, name)
            )
            for name in addresses:
                if stop.is_set():
                    return
                try:
                    after = self.status()["height"]
                    certificates = exchange(self.peers[name], f"/blocks?after={after}")
                    if not isinstance(certificates, list) or len(certificates) > SYNC_BATCH:
                        continue
                    for certificate in certificates:
                        self.commit(certificate)
                    if certificates:
                        break
                except (OSError, ValueError, crypto.CryptoError):
                    continue


class Handler(BaseHTTPRequestHandler):
    @property
    def node(self):
        return self.server.node

    def setup(self):
        self.request.settimeout(REQUEST_TIMEOUT)
        super().setup()

    def log_message(self, message, *args):
        LOGGER.debug(message, *args)

    def parse_request(self):
        if not super().parse_request():
            return False
        port = self.node.port
        hosts = self.headers.get_all("Host", [])
        if hosts not in ([f"127.0.0.1:{port}"], [f"localhost:{port}"]):
            self.respond(400, {"error": "invalid loopback Host header"})
            return False
        return True

    def respond(self, status, value):
        body = codec.canonical(value)
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    def read_body(self):
        lengths = self.headers.get_all("Content-Length", [])
        if self.headers.get("Transfer-Encoding") is not None or len(lengths) != 1:
            raise RequestFailure(400, "one Content-Length header is required")
        if not re.fullmatch(r"[0-9]{1,7}", lengths[0]):
            raise RequestFailure(400, "invalid Content-Length")
        length = int(lengths[0])
        if not 0 < length <= MAX_REQUEST:
            raise RequestFailure(413, "request size exceeds the accepted range")
        if self.headers.get_content_type() != "application/json":
            raise RequestFailure(415, "use application/json")
        body = self.rfile.read(length)
        if len(body) != length:
            raise RequestFailure(400, "incomplete request body")
        return codec.loads(body)

    def do_GET(self):
        if self.path == "/health":
            self.respond(200, {"ok": True})
        elif self.path == "/status":
            self.respond(200, self.node.status())
        elif self.path == "/blocks":
            self.respond(200, self.node.block_batch(0))
        else:
            match = re.fullmatch(r"/blocks\?after=(0|[1-9][0-9]{0,18})", self.path)
            if match and int(match[1]) <= codec.MAX_SAFE_INTEGER:
                self.respond(200, self.node.block_batch(int(match[1])))
            else:
                self.respond(404, {"error": "unknown endpoint"})

    def do_POST(self):
        operations = {
            "/submit": self.node.submit,
            "/_vote": self.node.vote,
            "/_commit": self.node.commit,
        }
        operation = operations.get(self.path)
        if operation is None:
            self.respond(404, {"error": "unknown endpoint"})
            return
        try:
            result = operation(self.read_body())
        except RequestFailure as exc:
            self.respond(exc.status, {"error": str(exc)})
        except ValueError as exc:
            self.respond(400, {"error": str(exc)})
        except crypto.CryptoError:
            self.respond(503, {"error": "local cryptographic operation unavailable"})
        except TimeoutError:
            self.respond(408, {"error": "request timed out"})
        else:
            self.respond(200, result)


class Server(ThreadingHTTPServer):
    request_queue_size = 32

    def __init__(self, node):
        self.node = node
        self.slots = threading.BoundedSemaphore(32)
        super().__init__(("127.0.0.1", node.port), Handler)

    def process_request(self, request_socket, address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request_socket)
            return
        try:
            super().process_request(request_socket, address)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self, request_socket, address):
        try:
            super().process_request_thread(request_socket, address)
        finally:
            self.slots.release()


def read_json(path):
    return codec.loads(Path(path).read_bytes())


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--genesis", required=True)
    parser.add_argument("--config", required=True)
    parser.add_argument("--id", required=True)
    parser.add_argument("--keys", required=True)
    parser.add_argument("--db", required=True)
    parser.add_argument("--avoid-family", action="append", default=[], choices=crypto.ALGORITHMS)
    args = parser.parse_args(argv)

    os.umask(0o077)
    node = Node(
        read_json(args.genesis),
        read_json(args.config),
        args.id,
        read_json(args.keys),
        args.db,
        args.avoid_family,
    )
    stop = threading.Event()
    with Server(node) as server:
        sync = threading.Thread(target=node.synchronize, daemon=True, args=(stop,))
        sync.start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            stop.set()


if __name__ == "__main__":
    main()
