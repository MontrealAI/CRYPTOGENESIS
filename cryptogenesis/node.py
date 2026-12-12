"""Durable validator voting and a loopback-only research transport.

One durable vote per height provides safety; it is deliberately NOT a full BFT
protocol. Conflicting proposals can halt progress because there is no view change.
"""

from __future__ import annotations

from copy import deepcopy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import secrets
import sqlite3
import stat
import threading
from urllib.parse import urlsplit

from . import certified_time, evm_storage, state_pages
from .codec import canonical, loads
from .crypto import SUPPORTED_ALGORITHMS, OpenSSLCrypto
from .ledger import Ledger, _identifier, block_id, block_message
from .wallet import load_wallet, read_json, sign_message, write_json

MAX_REQUEST = 4 * 1024 * 1024


class NodeError(ValueError):
    pass


def replay_export(data: dict, crypto=None) -> Ledger:
    if type(data) is not dict or set(data) != {"format", "genesis", "blocks"} or data["format"] != "cryptogenesis.ledger.v1":
        raise NodeError("invalid ledger export schema")
    if type(data["blocks"]) is not list or len(data["blocks"]) > 10000:
        raise NodeError("invalid exported block count")
    ledger = Ledger(data["genesis"], crypto=crypto)
    for block in data["blocks"]:
        ledger.commit(block)
    return ledger


class Store:
    """Append-only certified blocks and signer locks, with fsync-backed transactions."""

    _ledger_type = Ledger

    def __init__(self, directory: Path, genesis: dict, *, validator: str | None = None,
                 keys=None, crypto=None, wallet_resolver=None, certified_base=None, federation_history=None):
        self.directory = Path(directory)
        if self.directory.is_symlink():
            raise NodeError("node directory must not be a symbolic link")
        self.directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        directory_info = self.directory.stat()
        if not stat.S_ISDIR(directory_info.st_mode) or directory_info.st_mode & 0o077:
            raise NodeError("node directory must be private with mode 0700")
        self.crypto = crypto if crypto is not None else OpenSSLCrypto()
        self.live_clock = certified_time.LiveClock()
        # Validate the trust anchor before writing metadata or accepting paths
        # derived from its identity fields.
        self.ledger = self._ledger_type(genesis, crypto=self.crypto)
        if certified_base is not None:
            if (self._ledger_type is Ledger or not isinstance(certified_base, self._ledger_type)
                    or certified_base.chain_id != self.ledger.chain_id or not certified_base.height):
                raise NodeError("invalid independently verified native checkpoint")
            self.ledger = certified_base.fork()
        if federation_history is not None:
            federation_history.bind(self.ledger)
        self.base_height = self.ledger.height
        if self._ledger_type is Ledger and validator is not None and "round_protocol" in genesis:
            raise NodeError("this genesis requires a native round peer for validator signing")
        self.membership = "validator_membership" in genesis
        self.validator, self.keys = validator, keys
        self.wallet_resolver = wallet_resolver
        self.signing_policy_version = None
        self.mutex = threading.RLock()
        self._lock = None
        self.db = None
        lock_path = self.directory / "process.lock"
        db_path = self.directory / "ledger.sqlite3"
        if lock_path.is_symlink() or db_path.is_symlink():
            raise NodeError("node storage must not use symbolic links")
        try:
            descriptor = os.open(lock_path, os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0), 0o600)
            self._lock = os.fdopen(descriptor, "a+b")
            if not stat.S_ISREG(os.fstat(self._lock.fileno()).st_mode):
                raise NodeError("process lock must be a regular file")
            import fcntl
            fcntl.flock(self._lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if not db_path.exists():
                descriptor = os.open(db_path, os.O_CREAT | os.O_EXCL | os.O_RDWR, 0o600)
                os.close(descriptor)
            self.db = sqlite3.connect(db_path, timeout=10, isolation_level=None, check_same_thread=False)
            self.db.execute("PRAGMA journal_mode=WAL")
            self.db.execute("PRAGMA synchronous=FULL")
            self.db.execute("CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            self.db.execute("CREATE TABLE IF NOT EXISTS blocks (height INTEGER PRIMARY KEY, id TEXT UNIQUE NOT NULL, data TEXT NOT NULL)")
            self.db.execute("CREATE TABLE IF NOT EXISTS votes (height INTEGER PRIMARY KEY, id TEXT NOT NULL, data TEXT NOT NULL)")
            original = self.db.execute("SELECT value FROM metadata WHERE key='genesis'").fetchone()
            if original is None:
                self.db.execute("INSERT INTO metadata VALUES ('genesis', ?)", (canonical(genesis).decode(),))
            elif original[0] != canonical(genesis).decode():
                raise NodeError("genesis does not match the pinned node database")
            retained_base = self.db.execute("SELECT value FROM metadata WHERE key='verified_snapshot'").fetchone()
            required_base = None if certified_base is None else canonical({
                "height": self.base_height, "tip": self.ledger.tip, "state_root": self.ledger.state_commitment(),
            }).decode()
            if retained_base is not None and retained_base[0] != required_base:
                raise NodeError("native store requires its originally authenticated checkpoint")
            if retained_base is None and required_base is not None:
                if self.db.execute("SELECT 1 FROM blocks UNION ALL SELECT 1 FROM votes LIMIT 1").fetchone():
                    raise NodeError("checkpoint bootstrapping requires a fresh native store")
                self.db.execute("INSERT INTO metadata VALUES ('verified_snapshot',?)", (required_base,))
            signer = self.db.execute("SELECT value FROM metadata WHERE key='validator'").fetchone()
            enrolled = self.db.execute("SELECT value FROM metadata WHERE key='membership_bootstrap'").fetchone()
            initial = set(self.ledger._state["validators"])
            if validator is not None:
                _identifier(validator, "validator")
                if validator not in initial and (
                    not self.membership or signer is None or enrolled is None
                ):
                    raise NodeError("validator is outside genesis; install its independently pinned membership history first")
                if signer is not None and signer[0] != validator:
                    raise NodeError("validator identity does not match the pinned node database")
                if signer is None:
                    if self.db.execute("SELECT 1 FROM votes LIMIT 1").fetchone():
                        raise NodeError("unidentified persisted vote locks require offline review")
                    self.db.execute("INSERT INTO metadata VALUES ('validator', ?)", (validator,))
                    signer = (validator,)
            self._pinned_validator = signer[0] if signer is not None else None
            bootstrap = loads(enrolled[0]) if enrolled is not None else None
            if bootstrap is not None and (
                type(bootstrap) is not dict or set(bootstrap) != {"validator", "height", "tip"}
                or not self.membership or self._pinned_validator is None
                or bootstrap["validator"] != self._pinned_validator or bootstrap["validator"] in initial
                or type(bootstrap["height"]) is not int or bootstrap["height"] < 1
            ):
                raise NodeError("invalid installed membership anchor")
            votes = {}
            for height, identifier, data in self.db.execute("SELECT height, id, data FROM votes ORDER BY height"):
                if type(height) is not int or height < 1 or self._pinned_validator is None:
                    raise NodeError("invalid persisted vote lock")
                votes[height] = (identifier, data)
            for height, identifier, data in self.db.execute("SELECT height, id, data FROM blocks ORDER BY height"):
                if type(height) is not int or height != self.ledger.height + 1:
                    raise NodeError("stored block sequence is invalid")
                # A lock may concern a different valid proposal from the one
                # eventually certified. Verify it under the PRE-height policy,
                # before any validator-key rotation or family retirement.
                if height in votes:
                    self._read_vote_lock(self.ledger, height, *votes.pop(height))
                self._replay_stored_block(height, data)
                if self.ledger.height != height or self.ledger.tip != identifier:
                    raise NodeError("stored block index or commitment was altered")
                if bootstrap is not None and bootstrap["height"] == height:
                    if bootstrap["tip"] != identifier or self._pinned_validator not in self.ledger._state["validators"]:
                        raise NodeError("installed membership anchor no longer proves this validator")
                    bootstrap = None
            if bootstrap is not None:
                raise NodeError("installed membership checkpoint is missing")
            for height, (identifier, data) in votes.items():
                if height != self.ledger.height + 1:
                    raise NodeError("persisted vote lock does not extend the stored chain")
                self._read_vote_lock(self.ledger, height, identifier, data)
            if keys is not None or wallet_resolver is not None:
                parked = self.ledger.committee_test and self.validator not in self.ledger._state["validators"]
                if self._retired() or parked:
                    self.keys = None
                else:
                    self._check_signing_keys()
        except Exception:
            self.close()
            raise

    def close(self):
        if self.db is not None:
            self.db.close()
            self.db = None
        if self._lock is not None:
            self._lock.close()
            self._lock = None

    def _replay_stored_block(self, height, data):
        self.ledger.commit(self._decode_stored_block(height, data))

    def _encode_stored_block(self, block):
        return canonical(block).decode()

    def _decode_stored_block(self, _height, data):
        return loads(data)

    def _matches_stored_block(self, _height, data, block):
        return data == canonical(block).decode()

    def status(self):
        with self.mutex:
            state = self.ledger.state
            compute = state.get("compute", {})
            if "evm" in compute and evm_storage.ACTIVATION in compute:
                compute["evm"] = {address: evm_storage.header(record)
                                  for address, record in compute["evm"].items()}
            result = {"version": "0.1.0", "chain_id": self.ledger.chain_id,
                      "height": self.ledger.height, "tip": self.ledger.tip,
                      "validator": self.validator, "state": state,
                      "mode": "experimental-coordinated-quorum"}
            if self.membership:
                if self._retired(state):
                    phase = "retired-read-only"
                elif self.validator in state["validators"]:
                    phase = "active"
                else:
                    phase = "observer"
                result["validator_membership"] = phase
            return result

    def _retired(self, state=None):
        if not self.membership or self.validator is None:
            return False
        current = self.ledger._state if state is None else state
        if self.ledger.committee_test:
            return current[state_pages.VALIDATOR_RESERVATIONS].get(self.validator, {}).get("exited", False)
        return self.validator in current["retired_validators"]

    def install_member(self, validator, archive, expected_tip, keys, *, blocks=None):
        """Pin an incoming role and verified history together, before it can vote."""
        from .archive import verify_archive

        _identifier(validator, "validator")
        with self.mutex:
            if self.validator is not None or not self.membership:
                raise NodeError("membership installation requires an opted-in observer store")
            if validator in self.ledger.genesis["validators"]:
                raise NodeError("genesis validators must keep their original signer stores")
            if self._pinned_validator is not None or self.ledger.height != self.base_height:
                if (self._pinned_validator == validator and self.ledger.tip == expected_tip
                        and self.ledger._state["validators"].get(validator) is not None):
                    policy = self.ledger._state["validators"][validator]
                    if {algorithm: key.public_key for algorithm, key in keys.items()} == policy["keys"]:
                        return {"validator": validator, "height": self.ledger.height, "tip": self.ledger.tip}
                raise NodeError("refusing to replace a previously installed signer or history")

            def save(ledger, block):
                if block is not None:
                    self.db.execute("INSERT INTO blocks VALUES (?, ?, ?)",
                                    (ledger.height, ledger.tip, self._encode_stored_block(block)))

            self.db.execute("BEGIN IMMEDIATE")
            try:
                if blocks is None:
                    installed = verify_archive(archive, expected_chain_id=self.ledger.chain_id, expected_tip=expected_tip,
                                               crypto=self.crypto, ledger_type=self._ledger_type, observe_state=save)
                else:
                    installed = self.ledger.fork()
                    for block in blocks:
                        installed.commit(block)
                        save(installed, block)
                    if installed.tip != expected_tip:
                        raise NodeError("streamed membership history differs from the trusted terminal commitment")
                current = installed._state["validators"].get(validator)
                if current is None or {name: key.public_key for name, key in keys.items()} != current["keys"]:
                    raise NodeError("certified history does not authorize the installed wallet for this validator")
                anchor = {"validator": validator, "height": installed.height, "tip": installed.tip}
                self.db.execute("INSERT INTO metadata VALUES ('validator', ?)", (validator,))
                self.db.execute("INSERT INTO metadata VALUES ('membership_bootstrap', ?)", (canonical(anchor).decode(),))
                self.db.execute("COMMIT")
            except BaseException:
                self.db.execute("ROLLBACK")
                raise
            self.ledger = installed
            self._pinned_validator = validator
            return anchor

    def export(self):
        if self.base_height:
            raise NodeError("checkpoint-backed peers expose a certified suffix")
        with self.mutex:
            return {"format": "cryptogenesis.ledger.v1", "genesis": self.ledger.genesis,
                    "blocks": [self._decode_stored_block(*row) for row in self.db.execute(
                        "SELECT height, data FROM blocks ORDER BY height")]}

    def _read_vote_lock(self, ledger, height, identifier, data):
        try:
            record = loads(data)
            if type(record) is not dict or set(record) != {"format", "proposal", "vote"} or record["format"] != "cryptogenesis.vote-lock.v1":
                raise NodeError("invalid persisted vote lock schema")
            proposal, vote = record["proposal"], record["vote"]
            if type(proposal) is not dict or type(vote) is not dict:
                raise NodeError("invalid persisted vote lock")
            if proposal.get("height") != height or type(proposal.get("height")) is not int:
                raise NodeError("persisted vote height mismatch")
            if vote.get("validator") != self._pinned_validator or vote.get("block_id") != identifier:
                raise NodeError("persisted vote identity or commitment mismatch")
            ledger.validate_vote(proposal, vote)
            return record
        except (ValueError, TypeError, KeyError) as exc:
            raise NodeError("persisted vote lock failed validation; retain storage for offline review") from exc

    def _check_signing_keys(self):
        if self.validator is None:
            raise NodeError("this node has no signing role")
        state = self.ledger._state
        policy = state["validators"].get(self.validator)
        if policy is None:
            raise NodeError("validator is no longer authorized to sign")
        if self.wallet_resolver is not None and self.signing_policy_version != policy["version"]:
            self.keys = self.wallet_resolver(deepcopy(policy), list(state["retired_families"]))
        if type(self.keys) is not dict:
            raise NodeError("this node has no signing role")
        if len(_matching_families(self.keys, policy, state["retired_families"])) < policy["threshold"]:
            raise NodeError("validator wallet lacks the current active keys; install the rotated wallet or inspect retired families")
        self.signing_policy_version = policy["version"]

    def block(self, height):
        with self.mutex:
            row = self.db.execute("SELECT data FROM blocks WHERE height=?", (height,)).fetchone()
            if row is None:
                raise NodeError("block not available")
            return self._decode_stored_block(height, row[0])

    def pending_vote(self, context):
        """Return the next durable signed lock without changing signer state."""
        with self.mutex:
            height = self.ledger.height + 1
            expected = {"chain_id": self.ledger.chain_id, "height": height, "parent_hash": self.ledger.tip}
            if (type(context) is not dict or type(context.get("height")) is not int
                    or context != expected or self.validator not in self.ledger._state["validators"]):
                raise NodeError("vote inspection requires this validator's exact current parent")
            saved = self.db.execute("SELECT id, data FROM votes WHERE height=?", (height,)).fetchone()
            return {"record": self._read_vote_lock(self.ledger, height, *saved) if saved else None}

    def prepare_live_block(self, transactions):
        """Select a timestamp locally for a new live candidate when time is admitted."""
        with self.mutex:
            return certified_time.propose(self.ledger, transactions, self.live_clock)

    def vote(self, body):
        with self.mutex:
            if self.validator is None or (self.keys is None and self.wallet_resolver is None):
                raise NodeError("this node has no signing role")
            self._check_signing_keys()
            retired = self.ledger.finality_retired_families(body)
            height, identifier = body["height"], block_id(body)
            prior = self.db.execute("SELECT id, data FROM votes WHERE height=?", (height,)).fetchone()
            if prior:
                record = self._read_vote_lock(self.ledger, height, *prior)
                if prior[0] != identifier:
                    raise NodeError("validator is durably locked to a different proposal at this height")
                if record["proposal"] != body:
                    raise NodeError("persisted proposal differs from requested proposal")
                return record["vote"]
            certified_time.check_vote(self.ledger, body, self.live_clock)
            policy = deepcopy(self.ledger._state["validators"][self.validator])
            signatures = self._sign_vote(body, policy, retired)
            vote = {"validator": self.validator, "block_id": identifier, "signatures": signatures}
            self.ledger.validate_vote(body, vote)
            lock = {"format": "cryptogenesis.vote-lock.v1", "proposal": body, "vote": vote}
            # The lock and exact randomized signature are durable before returning.
            self.db.execute("BEGIN IMMEDIATE")
            try:
                self.db.execute("INSERT INTO votes VALUES (?, ?, ?)",
                                (height, identifier, canonical(lock).decode()))
                self.db.execute("COMMIT")
            except Exception:
                self.db.execute("ROLLBACK")
                raise
            return vote

    def _sign_vote(self, body, policy, retired):
        signatures = sign_message(self.crypto, self.keys, self.ledger.finality_message(body), retired=retired, policy=policy)
        if len({SUPPORTED_ALGORITHMS[algorithm].family for algorithm in signatures}) < policy["threshold"]:
            raise NodeError("validator lacks enough active authorized signing keys")
        return signatures

    def commit(self, block):
        with self.mutex:
            if self._retired():
                raise NodeError("retired validators serve their historical archive read-only")
            if type(block) is not dict or type(block.get("body")) is not dict:
                raise NodeError("invalid block envelope")
            height = block["body"].get("height")
            if type(height) is not int:
                raise NodeError("invalid block height")
            existing = self.db.execute("SELECT data FROM blocks WHERE height=?", (height,)).fetchone()
            if existing:
                if not self._matches_stored_block(height, existing[0], block):
                    raise NodeError("different data already committed at this height")
                return {"height": height, "block_id": block_id(block["body"]), "already_committed": True}
            staged = self.ledger.fork()
            receipt = staged.commit(block)
            self.db.execute("BEGIN IMMEDIATE")
            try:
                self.db.execute("INSERT INTO blocks VALUES (?, ?, ?)", (height, staged.tip, self._encode_stored_block(block)))
                self.db.execute("COMMIT")
            except Exception:
                self.db.execute("ROLLBACK")
                raise
            self.ledger = staged
            if self._retired():
                self.keys = None
                self.signing_policy_version = None
            return receipt


class ResearchServer(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 8

    def __init__(self, address, store, token, report=None, *, read_only=False):
        if address[0] != "127.0.0.1":
            raise NodeError("the reference transport binds only to 127.0.0.1")
        if type(token) is not str or not 32 <= len(token) <= 256 or not token.isascii() or any(not (char.isalnum() or char in "-_") for char in token):
            raise NodeError("a strong local control token is required")
        if type(read_only) is not bool:
            raise NodeError("read_only must be a boolean")
        self.read_only = read_only
        self.store, self.token, self.report = store, token, report
        self.slots = threading.BoundedSemaphore(8)
        super().__init__(address, Handler)

    def get_request(self):
        socket, address = super().get_request()
        socket.settimeout(10)
        return socket, address

    def process_request(self, request, client_address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except Exception:
            self.slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()


class Handler(BaseHTTPRequestHandler):
    server_version = "CRYPTOGENESIS/0.1"
    sys_version = ""

    def log_message(self, *_):
        pass  # Never echo request headers, credentials, or malformed payloads.

    def _respond(self, code, data, content_type="application/json"):
        payload = canonical(data) if content_type == "application/json" else data
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'")
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(payload)

    def _local_request(self):
        expected = f"127.0.0.1:{self.server.server_port}"
        origins = self.headers.get_all("Origin", [])
        return self.headers.get_all("Host", []) == [expected] and origins in ([], [f"http://{expected}"])

    def do_GET(self):
        if not self._local_request():
            self._respond(403, {"error": "local origin required"})
            return
        route = urlsplit(self.path)
        if route.query or route.fragment:
            self._respond(404, {"error": "unknown route"})
            return
        if route.path in ("/health", "/state"):
            self._respond(200, self.server.store.status())
        elif route.path == "/genesis":
            self._respond(200, self.server.store.ledger.genesis)
        elif (route.path.startswith("/blocks/") and route.path[8:].isascii()
              and route.path[8:].isdigit() and len(route.path[8:]) < 10):
            try:
                self._respond(200, self.server.store.block(int(route.path[8:])))
            except NodeError:
                self._respond(404, {"error": "block not available"})
        elif route.path == "/export":
            try:
                self._respond(200, self.server.store.export())
            except ValueError:
                self._respond(413, {"error": "use bounded block retrieval or the public archive on disk"})
        elif route.path == "/report":
            self._respond(200, self.server.report or {"status": "no experiment report loaded"})
        elif route.path in ("/", "/dashboard.js", "/dashboard.css"):
            name, mime = {"/": ("dashboard.html", "text/html; charset=utf-8"),
                          "/dashboard.js": ("dashboard.js", "text/javascript; charset=utf-8"),
                          "/dashboard.css": ("dashboard.css", "text/css; charset=utf-8")}[route.path]
            self._respond(200, Path(__file__).with_name(name).read_bytes(), mime)
        else:
            self._respond(404, {"error": "unknown route"})

    def do_POST(self):
        if self.server.read_only:
            self._respond(403, {"error": "this server is read-only"})
            return
        authorization = self.headers.get_all("Authorization", [])
        if not self._local_request() or len(authorization) != 1 or not authorization[0].isascii() or not secrets.compare_digest(
                authorization[0], "Bearer " + self.server.token):
            self._respond(403, {"error": "authorized local control request required"})
            return
        lengths = self.headers.get_all("Content-Length", [])
        if (len(lengths) != 1 or not 1 <= len(lengths[0]) <= 10
                or not lengths[0].isascii() or not lengths[0].isdigit()
                or "Transfer-Encoding" in self.headers):
            self._respond(400, {"error": "one explicit Content-Length is required"})
            return
        size = int(lengths[0])
        if not 0 < size <= MAX_REQUEST:
            self._respond(413, {"error": "request size exceeds limit"})
            return
        if self.headers.get_all("Content-Type", []) != ["application/json"]:
            self._respond(415, {"error": "application/json required"})
            return
        try:
            raw = self.rfile.read(size)
            if len(raw) != size:
                raise NodeError("incomplete request")
            data = loads(raw)
            if self.path == "/vote":
                result = self.server.store.vote(data)
            elif self.path == "/commit":
                result = self.server.store.commit(data)
            elif self.path == "/pending-vote":
                result = self.server.store.pending_vote(data)
            else:
                self._respond(404, {"error": "unknown route"})
                return
            self._respond(200, result)
        except (ValueError, TypeError, KeyError, sqlite3.Error):
            self._respond(422, {"error": "proposal rejected; verify policy, state, quorum, or durable vote lock"})
        except (TimeoutError, OSError):
            self._respond(503, {"error": "node operation unavailable"})


def _matching_families(keys, policy, retired):
    families = set()
    for algorithm, key in keys.items():
        if algorithm not in SUPPORTED_ALGORITHMS or getattr(key, "algorithm", None) != algorithm:
            raise NodeError("invalid validator signing key")
        family = SUPPORTED_ALGORITHMS[algorithm].family
        if family not in retired and policy["keys"].get(algorithm) == getattr(key, "public_key", None):
            families.add(family)
    return families


def _resolve_wallet(root, validator, backend, policy, retired):
    # A policy transition can commit before its delivery receipt reaches the
    # operator. Read the durable candidate at the certified version first,
    # then consider a primary wallet with sufficient matching active keys.
    name = f"{validator}.wallet.json"
    versioned = f"{validator}.v{policy['version']}.wallet.json"
    for candidate in (versioned, name):
        try:
            keys = load_wallet(root / "wallets" / candidate, backend)
            if len(_matching_families(keys, policy, retired)) >= policy["threshold"]:
                return keys
        except (ValueError, OSError):
            continue
    raise NodeError("no durable local validator wallet matches the certified signing policy")


def serve_node(directory: str, validator: str, port: int, ready: str | None = None):
    root = Path(directory)
    genesis = read_json(root / "genesis.json")
    crypto = OpenSSLCrypto()
    validated = Ledger(genesis, crypto=crypto)
    _identifier(validator, "validator")
    if validator not in validated._state["validators"] and "validator_membership" not in genesis:
        raise NodeError("validator is not registered in genesis")
    control = read_json(root / "control.json")
    if validator not in control["tokens"]:
        raise NodeError("validator lacks a local control token")

    def resolver(policy, retired):
        return _resolve_wallet(root, validator, crypto, policy, retired)

    store = Store(root / "nodes" / validator, genesis, validator=validator, crypto=crypto,
                  wallet_resolver=resolver)
    server = ResearchServer(("127.0.0.1", port), store, control["tokens"][validator])
    try:
        if ready:
            write_json(Path(ready), {"validator": validator, "url": f"http://127.0.0.1:{server.server_port}"})
        server.serve_forever(poll_interval=0.2)
    finally:
        server.server_close()
        store.close()
