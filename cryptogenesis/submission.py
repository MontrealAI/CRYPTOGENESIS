"""Durable, keyless transaction admission and a fenced native submission relay."""

from argparse import ArgumentParser
from contextlib import contextmanager
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import re
import socket
import sqlite3
from threading import BoundedSemaphore, Lock, Timer
from time import time
from urllib.parse import parse_qs, urlsplit

from . import browser_access as access
from .certified_time import preview_at_head
from .codec import canonical, loads
from .history_renewal import retained_checkpoint
from .ledger import LedgerError, _identifier, _integer, block_id
from .network import Coordinator
from .sdk import WitnessedClient, balance_proof
from .wallet import read_json
from .wallet_storage import private_directory

MAX_ENVELOPE = 128 * 1024
MAX_PENDING = 1024
MAX_ACTIVE = 8
REQUEST_SECONDS = 8
ACCOUNT_OPERATIONS = {
    "compute", "transfer", "sponsor_account", "sponsor_accounts", "rotate", "recover", "set_recovery", "clear_recovery",
}
COMMITMENT = re.compile(r"[0-9a-f]{96}:[0-9a-f]{96}")
TXID = re.compile(r"[0-9a-f]{64}")
RECEIPT = re.compile(r"/v1/transactions/([0-9a-f]{64})")
ACCOUNT = re.compile(r"/v1/accounts/([A-Za-z0-9][A-Za-z0-9_.:-]{0,63})")
BROWSER_SETTLEMENT = re.compile(r"/v1/browser-settlement/([0-9a-f]{64})(?:\?height=([1-9][0-9]{0,18}))?")
SETTLEMENT_SCHEMA = "cryptogenesis.wallet.browser-settlement.v1"
MAX_SETTLEMENT_BLOCKS = 12
SCHEMA = """
CREATE TABLE IF NOT EXISTS cursor (
    key INTEGER PRIMARY KEY CHECK (key = 0),
    chain_id TEXT NOT NULL, height INTEGER NOT NULL, tip TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS envelopes (
    serial INTEGER PRIMARY KEY,
    id TEXT NOT NULL UNIQUE, actor TEXT NOT NULL, nonce INTEGER NOT NULL, expiry INTEGER NOT NULL,
    envelope BLOB NOT NULL, state TEXT NOT NULL, admitted_height INTEGER NOT NULL,
    included_height INTEGER, included_block TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS pending_nonce ON envelopes(actor, nonce) WHERE state = 'queued';
CREATE INDEX IF NOT EXISTS queued_fee_sponsor_nonce ON envelopes
    (json_extract(CAST(envelope AS TEXT), '$.body.payload.fee_sponsor.account'),
     json_extract(CAST(envelope AS TEXT), '$.body.payload.fee_sponsor.nonce'))
    WHERE state = 'queued';
CREATE TABLE IF NOT EXISTS attempt (
    key INTEGER PRIMARY KEY CHECK (key = 0),
    id TEXT NOT NULL REFERENCES envelopes(id), proposal BLOB NOT NULL
);
CREATE TABLE IF NOT EXISTS offers (
    id TEXT PRIMARY KEY REFERENCES envelopes(id), count INTEGER NOT NULL
);
"""


class AdmissionError(ValueError):
    """An envelope, pool or relay operation was refused."""


class QueueFull(AdmissionError):
    pass


class ConflictingNonce(AdmissionError):
    pass


class StaleView(AdmissionError):
    pass


def transaction_id(item):
    return sha256(canonical(item)).hexdigest()


def reserved_nonces(body):
    yield body["actor"], body["nonce"]
    if body["kind"] in ("transfer", "compute") and "fee_sponsor" in body["payload"]:
        sponsor = body["payload"]["fee_sponsor"]
        yield sponsor["account"], sponsor["nonce"]


def nonce_occupant(connection, body, *, public_pool):
    # Both queries use the same write transaction as admission. CAST handles
    # canonical JSON bytes on SQLite releases with differing JSON BLOB rules.
    scope = "envelopes WHERE state='queued' AND" if public_pool else "pending WHERE"
    for account, nonce in reserved_nonces(body):
        result = connection.execute(
            f"SELECT id FROM {scope} (actor=? AND nonce=? OR "
            "json_extract(CAST(envelope AS TEXT), '$.body.payload.fee_sponsor.account')=? AND "
            "json_extract(CAST(envelope AS TEXT), '$.body.payload.fee_sponsor.nonce')=?) LIMIT 1",
            (account, nonce, account, nonce)).fetchone()
        if result is not None:
            return result[0]
    return None


def _row(value):
    if value is None:
        return None
    return {key: value[key] for key in ("id", "state", "admitted_height", "included_height", "included_block")}


class TransactionPool:
    def __init__(self, root, chain_id):
        if type(chain_id) is not str or not COMMITMENT.fullmatch(chain_id):
            raise AdmissionError("an independently trusted chain commitment is required")
        self.chain_id = chain_id
        try:
            self.root = private_directory(root, "the pool directory must be private and owned by its operator")
        except ValueError as error:
            raise AdmissionError(str(error)) from error
        self.database = self.root / "pool.sqlite"
        if self.database.is_symlink():
            raise AdmissionError("the pool database cannot be a symlink")
        with self._connect() as conn:
            conn.executescript(SCHEMA)
            conn.execute("INSERT OR IGNORE INTO cursor VALUES (0, ?, 0, ?)", (chain_id, chain_id))
            if conn.execute("SELECT chain_id FROM cursor").fetchone()[0] != chain_id:
                raise AdmissionError("pool is bound to another genesis")

    @contextmanager
    def _connect(self):
        conn = sqlite3.connect(self.database, timeout=2, isolation_level=None)
        try:
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA synchronous=FULL")
            conn.execute("PRAGMA foreign_keys=ON")
            yield conn
        finally:
            conn.close()

    @contextmanager
    def _write(self):
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                yield conn
                conn.commit()
            except BaseException:
                conn.rollback()
                raise

    def submit(self, item, ledger):
        if ledger.chain_id != self.chain_id:
            raise AdmissionError("admission view belongs to another genesis")
        raw = canonical(item)
        body = item.get("body") if type(item) is dict else None
        if (len(raw) > MAX_ENVELOPE or type(body) is not dict or type(body.get("kind")) is not str
                or body["kind"] not in ACCOUNT_OPERATIONS):
            raise AdmissionError("provide a bounded, signed public account operation")
        identity = sha256(raw).hexdigest()
        # Signature and balance verification runs before the short storage transaction.
        # Known retries preserve their original receipt, including after nonce advance.
        prior = self.receipt(identity)
        if prior is not None:
            return prior
        preview_at_head(ledger, [item])
        with self._write() as conn:
            duplicate = conn.execute("SELECT * FROM envelopes WHERE id=?", (identity,)).fetchone()
            if duplicate is not None:
                return _row(duplicate)
            height = conn.execute("SELECT height FROM cursor").fetchone()[0]
            if ledger.height < height:
                raise StaleView("the witnessed intake view is behind the relay")
            collision = nonce_occupant(conn, body, public_pool=True)
            if collision:
                raise ConflictingNonce("a different signed envelope already occupies this account nonce")
            queued = conn.execute("SELECT count(*) FROM envelopes WHERE state='queued'").fetchone()[0]
            if queued >= MAX_PENDING:
                raise QueueFull("admission queue is full")
            conn.execute(
                "INSERT INTO envelopes(id,actor,nonce,expiry,envelope,state,admitted_height) VALUES (?,?,?,?,?,'queued',?)",
                (identity, body["actor"], body["nonce"], body["valid_until"], raw, ledger.height),
            )
            return _row(conn.execute("SELECT * FROM envelopes WHERE id=?", (identity,)).fetchone())

    def receipt(self, identity):
        if type(identity) is not str or not TXID.fullmatch(identity):
            raise AdmissionError("invalid transaction ID")
        with self._connect() as conn:
            return _row(conn.execute("SELECT * FROM envelopes WHERE id=?", (identity,)).fetchone())

    def compact(self, retain_from):
        """Remove terminal cache entries before a verified local height."""
        if type(retain_from) is not int or retain_from < 1:
            raise AdmissionError("choose a positive retained receipt height")
        with self._write() as conn:
            height = conn.execute("SELECT height FROM cursor").fetchone()[0]
            if retain_from > height:
                raise AdmissionError("receipt compaction cannot pass certified history")
            obsolete = """state != 'queued' AND coalesce(included_height,expiry) < ?
                          AND id NOT IN (SELECT id FROM attempt)"""
            conn.execute("DELETE FROM offers WHERE id IN (SELECT id FROM envelopes WHERE " + obsolete + ")",
                         (retain_from,))
            removed = conn.execute("DELETE FROM envelopes WHERE " + obsolete, (retain_from,)).rowcount
        return {"removed_terminal_receipts": removed, "retained_from_height": retain_from}

    @contextmanager
    def _relay_lock(self):
        import fcntl

        descriptor = os.open(self.root / "relay.lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        with os.fdopen(descriptor, "r+b") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as error:
                raise AdmissionError("another local relay owns this pool") from error
            yield

    def _plans(self, ledger, blocks, *, reserve, count):
        if ledger.chain_id != self.chain_id or len(blocks) != ledger.height:
            raise AdmissionError("relay requires a verified history for the configured chain")
        if reserve and ledger.requires_certified_time:
            raise AdmissionError("certified-time chains require the native envelope relay")
        with self._write() as conn:
            cursor = conn.execute("SELECT height,tip FROM cursor").fetchone()
            height = cursor["height"]
            if height > ledger.height or (height and block_id(blocks[height - 1]["body"]) != cursor["tip"]):
                raise AdmissionError("certified history conflicts with the retained relay cursor")
            for block in blocks[height:]:
                body = block["body"]
                tip = block_id(body)
                for item in body["transactions"]:
                    conn.execute("UPDATE envelopes SET state='certified',included_height=?,included_block=? WHERE id=?",
                                 (body["height"], tip, transaction_id(item)))
            conn.execute("UPDATE cursor SET height=?,tip=? WHERE key=0", (ledger.height, ledger.tip))
            attempt = conn.execute("SELECT id,proposal FROM attempt").fetchone()
            if attempt is not None:
                if not reserve:
                    raise AdmissionError("a coordinated attempt exists on this pool")
                proposal = loads(attempt["proposal"])
                if proposal["height"] > ledger.height:
                    if (proposal["height"] != ledger.height + 1 or proposal["parent_hash"] != ledger.tip
                            or len(proposal["transactions"]) != 1
                            or transaction_id(proposal["transactions"][0]) != attempt["id"]):
                        raise AdmissionError("retained proposal differs from the certified parent or envelope")
                    ledger.validate_proposal(proposal)
                    return [(attempt["id"], proposal)]
                conn.execute("DELETE FROM attempt")
            conn.execute("UPDATE envelopes SET state='expired' WHERE state='queued' AND expiry<=?", (ledger.height,))
            accounts = ledger._state["accounts"]
            candidates = conn.execute("""SELECT envelopes.* FROM envelopes LEFT JOIN offers USING(id)
                                         WHERE state='queued' ORDER BY coalesce(offers.count, 0), serial""").fetchall()
            selected = []
            for candidate in candidates:
                item = loads(candidate["envelope"])
                body = item["body"]
                sponsor = body["payload"].get("fee_sponsor") if body["kind"] in ("transfer", "compute") else None
                if sponsor is not None:
                    payer = accounts[sponsor["account"]]
                    if sponsor["nonce"] < payer["nonce"] or sponsor["policy_version"] != payer["policy"]["version"]:
                        conn.execute("UPDATE envelopes SET state='superseded' WHERE id=?", (candidate["id"],))
                        continue
                record = accounts.get(candidate["actor"])
                if (record is None or candidate["nonce"] < record["nonce"]
                        or item["body"]["policy_version"] != record["policy"]["version"]):
                    conn.execute("UPDATE envelopes SET state='superseded' WHERE id=?", (candidate["id"],))
                    continue
                if candidate["nonce"] != record["nonce"]:
                    continue
                try:
                    if reserve:
                        proposal = ledger.prepare_block([item])
                    else:
                        # Native relays forward only signed envelopes. The peer chooses the live timestamp.
                        proposal = preview_at_head(ledger, [item])
                except LedgerError as error:
                    # Provider and policy failures are not stable rejection receipts.
                    # Try another account. The original signed envelope remains available.
                    if str(error) in {"insufficient balance", "insufficient fee sponsor balance", "invalid recipient or transfer proof",
                                      "sponsored registration requires a fresh account within capacity",
                                      "sponsored account batch exceeds the active reservation",
                                      "recipient has no available spend or recovery threshold"}:
                        continue
                    raise
                if reserve:
                    conn.execute("INSERT INTO attempt VALUES(0,?,?)", (candidate["id"], canonical(proposal)))
                else:
                    conn.execute("INSERT INTO offers VALUES (?,1) ON CONFLICT(id) DO UPDATE SET count=count+1",
                                 (candidate["id"],))
                selected.append((candidate["id"], proposal))
                if len(selected) == count:
                    break
            return selected

    def _next(self, ledger, blocks, *, reserve=True):
        selected = self._plans(ledger, blocks, reserve=reserve, count=1)
        return selected[0] if selected else None

    def drive(self, coordinator, witness_state):
        """One fail-closed relay iteration with a durable proposal and native quorum."""
        if coordinator.chain_id != self.chain_id:
            raise AdmissionError("relay coordinator is attached to another genesis")
        with self._relay_lock():
            pin = retained_checkpoint(witness_state)
            ledger, blocks = coordinator.snapshot(checkpoint=pin)
            planned = self._next(ledger, blocks)
            if planned is None:
                return {"state": "idle", "certified_height": ledger.height}
            identity, proposal = planned
            if retained_checkpoint(witness_state) != pin:
                raise AdmissionError("witness checkpoint changed before proposal delivery")
            pending = coordinator._pending_path(proposal)
            certified = pending.with_name(pending.stem + "-certified.json")
            if certified.exists():
                result = coordinator.resume(certified, checkpoint=pin, expected_proposal=proposal)
            else:
                pending = coordinator._save_proposal(proposal)
                result = coordinator.resume(pending, checkpoint=pin, expected_proposal=proposal)
            if result.get("block_id") != block_id(proposal):
                raise AdmissionError("coordinator returned a different proposal")
            # Public inclusion requires a subsequent verified snapshot. The result
            # from the coordinator alone never changes the public receipt.
            return {"state": "delivery-attempted", "id": identity, "height": result["height"],
                    "block_id": result["block_id"], "nodes": len(result["committed_nodes"])}

    def drive_native(self, snapshot, offer, witness_state, *, batch=False):
        """Relay envelope bytes only. Round peers choose and certify the proposal."""
        with self._relay_lock():
            pin = retained_checkpoint(witness_state)
            ledger, blocks = snapshot(pin)
            count = ledger.live_batch_limit if batch else 1
            planned = self._plans(ledger, blocks, reserve=False, count=count)
            if not planned:
                return {"state": "idle", "certified_height": ledger.height}
            if retained_checkpoint(witness_state) != pin:
                raise AdmissionError("witness checkpoint changed before envelope delivery")
            deliveries = []
            for identity, proposal in planned:
                result = offer(proposal["transactions"][0])
                deliveries.append({"state": "delivery-attempted", "id": identity,
                                   "peer_accepted": result.get("accepted") is True})
            return deliveries[0] if count == 1 else {"state": "delivery-attempted", "deliveries": deliveries}


class WitnessedView:
    def __init__(self, archive, trust_state):
        self.archive = archive
        self.trust_state = trust_state
        self.client = WitnessedClient(archive, trust_state)
        self.lock = Lock()

    def current(self):
        with self.lock:
            pin = retained_checkpoint(self.trust_state)
            if self.client._checkpoint != pin:
                self.client = WitnessedClient(self.archive, self.trust_state)
            return self.client._current()


class NativeWitnessedView:
    def __init__(self, genesis, chain_id, trust, head, seals):
        from qualification.native_history import NativeHistory, seal_reader
        self.trust, self.head = Path(trust), Path(head)
        self.history = NativeHistory(genesis, chain_id, seal_reader(seals), retain_blocks=False)
        self.lock = Lock()

    def current(self):
        with self.lock:
            pin = retained_checkpoint(self.trust)
            status = read_json(self.head)
            ledger, _ = self.history.advance(status["height"], status["tip"], checkpoint=pin)
            return ledger


class PublicSync:
    def __init__(self, snapshot=None, bundle=None, seals=None):
        self.snapshot, self.bundle, self.seals = snapshot, bundle, seals

    def get(self, path):
        if path == "/v1/sync/manifest" and self.snapshot:
            return read_json(self.snapshot / "manifest.json")
        if path == "/v1/sync/bundle" and self.bundle:
            return read_json(self.bundle)
        prefix = "/v1/sync/page/"
        if self.snapshot and path.startswith(prefix):
            page = path.removeprefix(prefix)
            if re.fullmatch(r"[0-9a-f]{96}-[0-9a-f]{96}", page):
                return read_json(self.snapshot / "pages" / (page + ".json"))
        prefix = "/v1/sync/seal/"
        if self.seals and path.startswith(prefix):
            height = path.removeprefix(prefix)
            if re.fullmatch(r"[1-9][0-9]{0,18}", height):
                return read_json(self.seals / f"{int(height):08d}.json")
        prefix = "/v1/sync/body/"
        if self.seals and path.startswith(prefix):
            height = path.removeprefix(prefix)
            if re.fullmatch(r"[1-9][0-9]{0,18}", height):
                source = self.seals / f"{int(height):08d}.json"
                if source.is_file():
                    return read_json(source)["native_block"]["body"]
        return None


def _browser_head(ledger, bundle, admitted, at_unix):
    if admitted is None and not access.test_network(ledger):
        raise ValueError("unsupported browser TEST checkpoint")
    statement = bundle["statement"] if admitted is None else admitted.checkpoint(ledger, bundle, at_unix)
    if (statement["chain_id"], statement["height"], statement["block_id"], statement["state_root"]) != (
            ledger.chain_id, ledger.height, ledger.tip, ledger.state_commitment()):
        raise ValueError("a witness bundle for the current certified head is required")
    return statement


def browser_checkpoint(ledger, bundle, accounts, *, admitted=None, at_unix=None):
    """Package public account proofs anchored to the current certified head."""
    if not 1 <= len(accounts) <= 12 or len(set(accounts)) != len(accounts):
        raise ValueError("invalid browser checkpoint account selection")
    _browser_head(ledger, bundle, admitted, int(time()) if at_unix is None else at_unix)
    return {"schema": "cryptogenesis.wallet.browser-checkpoint.v1", "checkpoint": bundle,
            "accounts": [balance_proof(ledger, account) for account in accounts]}


def browser_settlement(ledger, bundle, body_at, identifier, height=None, *, admitted=None, at_unix=None):
    """Authenticate an inclusion path from a transaction to the latest witness."""
    statement = _browser_head(ledger, bundle, admitted, int(time()) if at_unix is None else at_unix)
    floor = max(1, statement["height"] - MAX_SETTLEMENT_BLOCKS + 1)
    if height is not None:
        floor = _integer(height, floor, statement["height"], "browser settlement proof height")
    if type(identifier) is not str or not TXID.fullmatch(identifier):
        raise ValueError("invalid browser settlement identifier")
    block = statement["block_id"]
    bodies = []
    for index in range(statement["height"], floor - 1, -1):
        body = body_at(index)
        if (body is None or body["chain_id"] != ledger.chain_id or body["height"] != index
                or block_id(body) != block
                or (index == statement["height"] and body["state_root"] != statement["state_root"])):
            raise ValueError("certified settlement history is unavailable")
        if index == 1 and admitted is not None and block != admitted.first_block:
            raise ValueError("settlement history conflicts with the commissioned first block")
        bodies.append(body)
        if (height is None or index == height) and any(
                transaction_id(item) == identifier for item in body["transactions"]):
            return {"schema": SETTLEMENT_SCHEMA, "checkpoint": bundle, "id": identifier, "blocks": bodies}
        block = body["parent_hash"]
    raise ValueError("the requested transaction is not included in the selected history")


class AdmissionServer(ThreadingHTTPServer):
    request_queue_size = 32
    daemon_threads = True

    def __init__(self, port, view, pool, sync=None, *, browser_access=False, admitted=None):
        if admitted is not None:
            if not browser_access or sync is None:
                raise ValueError("SOV browser access requires a witnessed proof source")
            if admitted.chain_id != pool.chain_id:
                raise ValueError("browser access and transaction pool differ")
        self.view, self.pool = view, pool
        self.sync = sync
        self.browser_access = browser_access
        self.admitted = admitted
        self.slots = BoundedSemaphore(MAX_ACTIVE)
        super().__init__(("127.0.0.1", port), AdmissionHandler)

    def process_request(self, request, client_address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self, request, client_address):
        def end_request():
            try:
                request.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        deadline = Timer(REQUEST_SECONDS, end_request)
        deadline.daemon = True
        deadline.start()
        try:
            super().process_request_thread(request, client_address)
        finally:
            deadline.cancel()
            self.slots.release()


class AdmissionHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        return

    def _json(self, status, record):
        body = canonical(record)
        self.close_connection = True
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if self.server.browser_access and (
                self.path == "/v1/transactions" or self.path.startswith("/v1/browser-checkpoint?")
                or BROWSER_SETTLEMENT.fullmatch(self.path) or RECEIPT.fullmatch(self.path)):
            self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        if not self.server.browser_access or self.path != "/v1/transactions":
            return self._json(404, {"error": "unknown route"})
        if (self.headers.get("Access-Control-Request-Method") != "POST"
                or self.headers.get("Access-Control-Request-Headers", "").lower() != "content-type"):
            return self._json(400, {"error": "unsupported preflight"})
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "POST")
        self.send_header("Access-Control-Allow-Headers", "content-type")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_POST(self):
        if self.path != "/v1/transactions":
            return self._json(404, {"error": "unknown route"})
        sizes = self.headers.get_all("Content-Length", [])
        if (self.headers.get_all("Transfer-Encoding") or len(sizes) != 1
                or not re.fullmatch(r"[0-9]{1,6}", sizes[0]) or not 1 <= int(sizes[0]) <= MAX_ENVELOPE
                or self.headers.get_all("Content-Type", []) != ["application/json"]):
            return self._json(400, {"error": "provide one bounded JSON envelope"})
        try:
            size = int(sizes[0])
            raw = self.rfile.read(size)
            if len(raw) != size:
                return self._json(400, {"error": "incomplete JSON envelope"})
            item = loads(raw)
        except ValueError:
            return self._json(400, {"error": "invalid JSON envelope"})
        try:
            ledger = self.server.view.current()
            if self.server.admitted is not None:
                _browser_head(ledger, self.server.sync.get("/v1/sync/bundle"), self.server.admitted, int(time()))
            elif self.server.browser_access and not access.test_network(ledger):
                raise ValueError("SOV browser access requires authenticated public opening")
        except (ValueError, OSError, TypeError, KeyError):
            return self._json(503, {"error": "witnessed history unavailable"})
        try:
            receipt = self.server.pool.submit(item, ledger)
        except QueueFull:
            return self._json(429, {"error": "admission capacity reached"})
        except ConflictingNonce:
            return self._json(409, {"error": "account nonce already queued"})
        except (StaleView, sqlite3.Error):
            return self._json(503, {"error": "witnessed view or queue temporarily unavailable"})
        except ValueError:
            return self._json(400, {"error": "envelope refused under witnessed account policy"})
        self._json(202 if receipt["state"] == "queued" else 200, receipt)

    def do_GET(self):
        try:
            if self.server.browser_access and self.path.startswith("/v1/browser-checkpoint?") and self.server.sync:
                if len(self.path) > 1600:
                    return self._json(400, {"error": "invalid browser checkpoint request"})
                query = parse_qs(urlsplit(self.path).query, strict_parsing=True, max_num_fields=12)
                if set(query) != {"account"}:
                    return self._json(400, {"error": "invalid browser checkpoint request"})
                accounts = [_identifier(name, "browser checkpoint account") for name in query["account"]]
                bundle = self.server.sync.get("/v1/sync/bundle")
                if bundle is None:
                    return self._json(503, {"error": "witness bundle unavailable"})
                packet = browser_checkpoint(self.server.view.current(), bundle, accounts, admitted=self.server.admitted)
                self._json(200, packet)
                return
            settlement = BROWSER_SETTLEMENT.fullmatch(self.path)
            if self.server.browser_access and settlement and self.server.sync:
                bundle = self.server.sync.get("/v1/sync/bundle")
                if bundle is None:
                    return self._json(503, {"error": "witness bundle unavailable"})
                packet = browser_settlement(
                    self.server.view.current(), bundle, lambda height: self.server.sync.get(f"/v1/sync/body/{height}"),
                    settlement[1], int(settlement[2]) if settlement[2] else None, admitted=self.server.admitted,
                )
                return self._json(200, packet)
            if self.path.startswith("/v1/sync/") and self.server.sync:
                record = self.server.sync.get(self.path)
                if record is not None:
                    return self._json(200, record)
            match = RECEIPT.fullmatch(self.path)
            if match:
                receipt = self.server.pool.receipt(match[1])
                return self._json(200, receipt) if receipt else self._json(404, {"error": "receipt not found"})
            account = ACCOUNT.fullmatch(self.path)
            if self.path != "/v1/head" and account is None:
                return self._json(404, {"error": "unknown route"})
            ledger = self.server.view.current()
            head = {"chain_id": ledger.chain_id, "height": ledger.height, "tip": ledger.tip}
            if account:
                record = ledger._state["accounts"].get(account[1])
                if record is None:
                    return self._json(404, {"error": "account not found"})
                head.update(account=account[1], balance=str(record["balance"]), nonce=str(record["nonce"]))
            self._json(200, head)
        except (ValueError, OSError, TypeError, KeyError, sqlite3.Error):
            self._json(503, {"error": "witnessed view or queue unavailable"})


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    serve = sub.add_parser("serve", help="serve the keyless API on loopback")
    serve.add_argument("--archive", type=Path)
    serve.add_argument("--port", type=int, default=8794)
    serve.add_argument("--native-genesis", type=Path)
    serve.add_argument("--native-head", type=Path)
    serve.add_argument("--native-seals", type=Path)
    serve.add_argument("--sync-snapshot", type=Path)
    serve.add_argument("--sync-bundle", type=Path)
    serve.add_argument("--sync-seals", type=Path)
    serve.add_argument("--browser-access", action="store_true",
                       help="serve bounded browser proofs and allow cross-origin public transaction relay")
    serve.add_argument("--browser-profile", type=Path, help="the authenticated SOV public-opening profile")
    serve.add_argument("--browser-profile-pin", help="the independently retained SOV browser profile pin")
    queue = sub.add_parser("enqueue", help="admit a detached signed envelope without a web server")
    queue.add_argument("--archive", type=Path, required=True)
    queue.add_argument("--envelope", type=Path, required=True)
    drive = sub.add_parser("relay", help="perform one native delivery iteration in a separate process")
    drive.add_argument("--coordinator", type=Path, required=True)
    compact = sub.add_parser("compact", help="compact the disposable terminal receipt cache")
    compact.add_argument("--retain-from-height", type=int, required=True)
    compact.add_argument("--pool", type=Path, required=True)
    compact.add_argument("--chain-id", required=True)
    for command in (serve, queue, drive):
        command.add_argument("--pool", type=Path, required=True)
        command.add_argument("--chain-id", required=True)
        command.add_argument("--trust-state", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        pool = TransactionPool(args.pool, args.chain_id)
        if args.command == "compact":
            result = pool.compact(args.retain_from_height)
        elif args.command == "relay":
            result = pool.drive(Coordinator(args.coordinator), args.trust_state)
        else:
            native = ((args.native_genesis, args.native_head, args.native_seals)
                      if args.command == "serve" else ())
            if any(native):
                if not all(native) or args.archive:
                    parser.error("provide an archive or all of native genesis, mirrored head and certified seal directory")
                view = NativeWitnessedView(read_json(args.native_genesis), args.chain_id, args.trust_state,
                                           args.native_head, args.native_seals)
            elif args.archive:
                view = WitnessedView(args.archive, args.trust_state)
            else:
                parser.error("an independently witnessed archive or certified native source is required")
            if view.current().chain_id != pool.chain_id:
                raise AdmissionError("witnessed archive belongs to another chain")
            if args.command == "serve":
                if args.sync_snapshot and not args.sync_bundle:
                    parser.error("public state snapshots require a corresponding signed bundle")
                if bool(args.browser_profile) != bool(args.browser_profile_pin):
                    parser.error("supply the browser profile and its independent pin together")
                admitted = (access.Access(read_json(args.browser_profile), args.browser_profile_pin)
                            if args.browser_profile else None)
                source = PublicSync(args.sync_snapshot, args.sync_bundle, args.sync_seals or args.native_seals)
                with AdmissionServer(args.port, view, pool, source,
                                     browser_access=args.browser_access, admitted=admitted) as server:
                    server.serve_forever()
                return
            result = pool.submit(read_json(args.envelope), view.current())
    except (ValueError, OSError, sqlite3.Error) as error:
        parser.exit(2, f"{error}\n")
    print(canonical(result).decode())


if __name__ == "__main__":
    main()
