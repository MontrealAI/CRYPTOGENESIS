"""Admit signed valueless intents and learn authenticated live round proposals."""

from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor
from itertools import chain
import os
from pathlib import Path
from secrets import token_hex
import sqlite3
import stat
from time import monotonic, sleep

from cryptogenesis import certified_time
from cryptogenesis.codec import MAX_BYTES, canonical, digest, loads
from cryptogenesis.ledger import (
    COMMITTEE_TEST_PROFILE, FEDERATION_BODY_BYTES, FEDERATION_KINDS, MAX_NATIVE_BATCH_BYTES, MAX_TRANSACTIONS,
    LedgerError, NATIVE_ROUND_PROFILES, SOV_DYNAMIC_ROSTER_BODY_BYTES, SOV_DYNAMIC_ROSTER_OPERATION,
    SUSTAINED_ROUND_PROFILE,
    _integer, _object, block_id,
)
from cryptogenesis.submission import nonce_occupant
from cryptogenesis.wallet import _read_regular, read_json, write_json

from .chained_peer import SEAL_FORMAT
from .distributed_peer import FIELDS, ROUND_LIMIT, Peer, check_packet, leader, signed_message
from .prepared_pq import SUITES
from .restored_pq import REPLACEMENT
from .unified_network import GOVERNED_SEAL_FORMAT, SUSTAINED_SEAL_FORMAT, ROUND_WAIT, _Node, verify_certified
from .unified_rules import LIVE_MIGRATION_KINDS, STANDARD_LIVE_KINDS, Routes, StandardNativeLedger, live_intents


MAX_TRANSFER_BYTES = 64 * 1024
MAX_MIGRATION_BYTES = 192 * 1024
GOVERNED_ROUND_WAIT = 18.0
MAX_PENDING = 8
SUBMISSION_REQUEST = "intake-request.json"
SUBMISSION_RECEIPT = "intake-receipt.json"
SUBMISSION_WAIT = 12


def _wire_intent(item, *, governed, standard=False, committee_test=False, potential=False):
    _object(item, {"body", "signatures", "proof", "approvals"}, "live intent envelope")
    kind = _object(item["body"], label="live intent body").get("kind")
    committee_transfer = standard and kind == "transfer" and bool(item["approvals"])
    if kind == "transfer":
        payload = item["body"].get("payload")
        sponsored = type(payload) is dict and "fee_sponsor" in payload
        if (not sponsored and item["proof"] != {}) or (item["approvals"] != {} and not committee_transfer):
            raise LedgerError("live transfers cannot include possession or governance approvals")
    elif standard:
        if (type(kind) is not str or kind not in STANDARD_LIVE_KINDS
                and not (committee_test and kind == SOV_DYNAMIC_ROSTER_OPERATION)
                and not (potential and kind == "potential_test_action")):
            raise LedgerError("intent is outside standard live admission")
    elif not governed:
        raise LedgerError("ordinary intake accepts owner-signed transfers only")
    elif type(kind) is not str or kind not in LIVE_MIGRATION_KINDS:
        raise LedgerError("intent is outside governed live migration")
    wire = canonical(item)
    # Standard-ledger preview authenticates the quorum and founder authority
    # before accepting a governed transfer. Legacy payment limits still apply.
    transfer_limit = MAX_MIGRATION_BYTES if committee_transfer else MAX_TRANSFER_BYTES
    maximum = {"transfer": transfer_limit, "sponsor_accounts": MAX_NATIVE_BATCH_BYTES}
    limit = maximum.get(kind, MAX_MIGRATION_BYTES)
    if standard and potential and kind == "potential_test_action":
        # Exact inherited governed-roster wire budget leaves room for the
        # repeated proposal and signed round transcript.
        limit = SOV_DYNAMIC_ROSTER_BODY_BYTES - 4096
    if standard and kind in FEDERATION_KINDS:
        limit = FEDERATION_BODY_BYTES
    if standard and committee_test and kind == SOV_DYNAMIC_ROSTER_OPERATION:
        limit = SOV_DYNAMIC_ROSTER_BODY_BYTES
    if standard and kind == "founder_decision":
        payload = _object(item["body"].get("payload"), label="live Founder decision")
        if (payload.get("decision") in ("amend_continuity", "enroll_panel_plan", "panel_protective_pause",
                                        "panel_restoration_notice", "panel_restore_governor")
                or (payload.get("decision") == "enroll_contingency"
                    and type(payload.get("designation")) is dict
                    and "post_window_witness_policy" in payload["designation"])
                or (payload.get("decision") == "activate_contingency" and "continuity_book" in payload)):
            # Like roster changes, leave space for a repeated candidate and its round proofs.
            # Preview still checks the enrolled schema, exact parent, consents and all quorums.
            limit = SOV_DYNAMIC_ROSTER_BODY_BYTES - 4096
    if standard and kind == "admit_capability":
        from cryptogenesis import validator_compensation

        payload = item["body"].get("payload")
        if type(payload) is dict and payload.get("component") == validator_compensation.COMPONENT:
            limit = validator_compensation.MAX_ADMISSION_BYTES
    if len(wire) > limit:
        raise LedgerError("live intent exceeds the admission size bound")
    return wire


class TransferQueue:
    """A small, chain-bound journal of already authorized current-nonce transfers."""

    def __init__(self, path, ledger, *, governed=False, validate_intent=None):
        self.path = Path(path)
        self.chain_id = ledger.chain_id
        self.governed = governed
        self.standard = isinstance(ledger, StandardNativeLedger)
        self.validate_intent = validate_intent
        self.limit = MAX_TRANSACTIONS if self.standard and ledger.live_batch_limit > 1 else MAX_PENDING
        if self.path.is_symlink():
            raise LedgerError("transfer journal cannot be a symbolic link")
        self.db = sqlite3.connect(self.path)
        try:
            self.path.chmod(0o600)
            self.db.execute("PRAGMA synchronous=FULL")
            with self.db:
                self.db.execute("CREATE TABLE IF NOT EXISTS chain (slot INTEGER PRIMARY KEY, id TEXT NOT NULL)")
                self.db.execute("INSERT OR IGNORE INTO chain VALUES (1, ?)", (ledger.chain_id,))
                if self.db.execute("SELECT id FROM chain WHERE slot=1").fetchone() != (ledger.chain_id,):
                    raise LedgerError("transfer journal belongs to another chain")
                self.db.execute("""CREATE TABLE IF NOT EXISTS pending (
                    id TEXT PRIMARY KEY, actor TEXT NOT NULL, nonce INTEGER NOT NULL, envelope BLOB NOT NULL,
                    UNIQUE (actor, nonce))""")
            self.prune(ledger)
        except BaseException:
            self.close()
            raise

    def close(self):
        self.db.close()

    def admit(self, ledger, item):
        if ledger.chain_id != self.chain_id:
            raise LedgerError("transfer journal belongs to another chain")
        raw = _wire_intent(item, governed=self.governed, standard=self.standard,
                           committee_test=self.standard and ledger.committee_test)
        identity = digest("unified-live-transfer-v1", item)
        if self.db.execute("SELECT 1 FROM pending WHERE id=?", (identity,)).fetchone():
            return {"accepted": True, "duplicate": True, "id": identity}
        body = item["body"]
        # This runs the ledger's real current policy, signatures, balance, and nonce checks.
        certified_time.preview_at_head(ledger, [item])
        if self.validate_intent is not None:
            self.validate_intent(ledger, item)
        try:
            with self.db:
                self.db.execute("BEGIN IMMEDIATE")
                seen = nonce_occupant(self.db, body, public_pool=False)
                if seen:
                    if seen == identity:
                        return {"accepted": True, "duplicate": True, "id": identity}
                    raise LedgerError("another transfer already occupies this account nonce")
                if self.db.execute("SELECT count(*) FROM pending").fetchone()[0] >= self.limit:
                    raise LedgerError("live transfer queue is full")
                self.db.execute("INSERT INTO pending VALUES (?, ?, ?, ?)",
                                (identity, body["actor"], body["nonce"], raw))
        except sqlite3.IntegrityError as error:
            raise LedgerError("live transfer journal uniqueness check failed") from error
        return {"accepted": True, "duplicate": False, "id": identity}

    def pending(self):
        return [loads(raw) for (raw,) in self.db.execute("SELECT envelope FROM pending ORDER BY id")]

    def broadcast(self):
        pending, size = [], 2
        maximum = MAX_BYTES if self.limit == MAX_PENDING else MAX_BYTES // 2
        for (raw,) in self.db.execute("SELECT envelope FROM pending ORDER BY id"):
            size += len(raw) + 1
            if size > maximum:
                break
            pending.append(loads(raw))
        return canonical(pending)

    def prune(self, ledger):
        if ledger.chain_id != self.chain_id:
            raise LedgerError("transfer journal belongs to another chain")
        rows = self.db.execute("SELECT id, actor, nonce, envelope FROM pending LIMIT ?", (self.limit + 1,)).fetchall()
        if len(rows) > self.limit:
            raise LedgerError("stored transfer journal exceeds its capacity")
        with self.db:
            for identity, actor, nonce, raw in rows:
                try:
                    item = loads(raw)
                    _wire_intent(item, governed=self.governed, standard=self.standard,
                                 committee_test=self.standard and ledger.committee_test)
                    if (digest("unified-live-transfer-v1", item) != identity
                            or item["body"].get("actor") != actor or item["body"].get("nonce") != nonce):
                        raise LedgerError("stored transfer commitment differs from its bytes")
                    certified_time.preview_at_head(ledger, [item])
                    if self.validate_intent is not None:
                        self.validate_intent(ledger, item)
                except ValueError:
                    self.db.execute("DELETE FROM pending WHERE id=?", (identity,))


@contextmanager
def _private_directory(directory):
    descriptor = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        info = os.fstat(descriptor)
        if info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise LedgerError("live admission requires a private operator-owned state directory")
        yield descriptor
    finally:
        os.close(descriptor)


def submit(directory, item, *, governed=False, standard=False, committee_test=False):
    """Submit an already signed envelope to this operator's local durable mailbox."""
    import fcntl

    _wire_intent(item, governed=governed, standard=standard, committee_test=committee_test)
    directory = Path(directory)
    pending, replied = directory / SUBMISSION_REQUEST, directory / SUBMISSION_RECEIPT
    ticket = token_hex(16)
    deadline = monotonic() + SUBMISSION_WAIT
    with _private_directory(directory) as directory_fd:
        lock = os.open("intake-submit.lock", os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK,
                       0o600, dir_fd=directory_fd)
        try:
            info = os.fstat(lock)
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
                raise LedgerError("live admission producer lock must be private")
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            while pending.exists():
                if monotonic() >= deadline:
                    raise TimeoutError("the live intake request is still pending")
                sleep(0.04)
            write_json(pending, {"request": ticket, "envelope": item})
            while monotonic() < deadline:
                if replied.exists():
                    record = _read_regular(replied, private=True)
                    if record["request"] == ticket:
                        return record["receipt"]
                sleep(0.04)
        finally:
            os.close(lock)
    raise TimeoutError("the live intake receipt is pending; retain the submitted envelope")


def submit_file(directory, path, *, governed=False, standard=False, committee_test=False):
    return submit(directory, read_json(path), governed=governed, standard=standard, committee_test=committee_test)


class LiveRoutes(Routes):
    """Learn authorized bodies without changing the certified-parent round anchor."""

    def __init__(self, ledger, *, governed=False, outages=(), validate_intent=None):
        empty = certified_time.preview_at_head(ledger, [])
        super().__init__(ledger, [empty], outages=outages, prepared_timeouts=governed)
        self.governed = governed
        self.standard = isinstance(ledger, StandardNativeLedger)
        self.validate_intent = validate_intent
        self.ordinary = self.routes[block_id(empty)]
        self.routes.clear()
        self.proposals = ()

    def _packet_routes(self, packet):
        if packet["kind"] == "timeout":
            return self.prepared_timeouts or (self.ordinary,)
        return super()._packet_routes(packet)

    def _intent(self, proposal):
        transactions = live_intents(self.ledger, proposal, standard=self.standard, governed=self.governed)
        for transaction in transactions:
            _wire_intent(transaction, governed=self.governed, standard=self.standard,
                         committee_test=self.standard and self.ledger.committee_test,
                         potential=self.standard and "potential_research" in self.ledger.genesis)
            if self.validate_intent is not None:
                self.validate_intent(self.ledger, transaction)
        return transactions[0]["body"]

    def add(self, proposal):
        commitment = block_id(proposal)
        if commitment not in self.routes:
            self._intent(proposal)
            route = self.route(self.ledger.finality_retired_families(proposal))
            self.proposals = (*self.proposals, commitment)
            self.routes[commitment] = route
        return commitment

    def announcement(self, record):
        _object(record, {"body", "packet"}, "live round announcement")
        packet = _object(record["packet"], FIELDS["proposal"], "live proposal packet")
        number = _integer(packet["round"], 0, getattr(self, "round_limit", ROUND_LIMIT), "live proposal round")
        roster = tuple(sorted(self.state["validators"]))
        if (packet["kind"] != "proposal" or packet["validator"] != leader(roster, number, self.anchor["height"])
                or packet["proposal"] != block_id(record["body"])):
            raise LedgerError("live proposal lacks the scheduled signing identity or commitment")
        _integer(packet["prior"], -1, number - 1, "live proposal proof round")
        intent = self._intent(record["body"])
        pair, excluded = self.ordinary
        if intent["kind"] == "retire_family":
            family = _object(intent.get("payload"), {"family"}, "live retirement payload")["family"]
            pair, excluded = self.route(self.ledger.governance_retired_families(family))
        signed = _object(packet["signatures"], label="live proposal signatures")
        if signed.keys() != set(pair):
            raise LedgerError("live proposal must use the exact signing pair for this intent")
        self.ledger._authorize(self.state["validators"][packet["validator"]], signed,
                               signed_message(self, packet), excluded, exclude_retired=True)
        self.add(record["body"])


class LivePeer(Peer):
    def __init__(self, identity, store, db, rules, server, queue, install, *, additional_announcements=()):
        self.queue = queue
        self.announcements = {}
        available = {}
        db.execute("PRAGMA synchronous=FULL")
        db.execute("CREATE TABLE IF NOT EXISTS candidates (round INTEGER PRIMARY KEY, record BLOB NOT NULL)")
        for number, raw in db.execute("SELECT round, record FROM candidates ORDER BY round"):
            record = loads(raw)
            rules.announcement(record)
            if number != record["packet"]["round"]:
                raise LedgerError("stored live candidate round differs from the signed message")
            self.announcements[number] = record
            available[record["packet"]["proposal"]] = record["body"]
        for record in additional_announcements:
            rules.announcement(record)
            packet = record["packet"]
            self.announcements.setdefault(packet["round"], record)
            available[packet["proposal"]] = record["body"]
        super().__init__(identity, store, db, rules, [available[c] for c in rules.proposals],
                         store.keys, server, None, install=install,
                         round_wait=GOVERNED_ROUND_WAIT if rules.governed else ROUND_WAIT)
        for record in self.announcements.values():
            self.receive(record["packet"])
        self.publish_announcements()

    def publish_announcements(self):
        self.server.sealed["/live-proposals"] = canonical(
            [self.announcements[index] for index in sorted(self.announcements)]
        )

    def record_outbox(self, packet):
        if packet["kind"] != "proposal":
            return super().record_outbox(packet)
        number = packet["round"]
        record = {"body": self.proposals[packet["proposal"]], "packet": packet}
        existing = self.announcements.get(number)
        if existing is not None and existing != record:
            raise LedgerError("live proposer cannot replace its authenticated candidate in this round")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            if existing is None:
                self.db.execute("INSERT INTO candidates VALUES (?, ?)", (number, canonical(record)))
            super().record_outbox(packet)
            self.db.execute("COMMIT")
        except BaseException:
            self.db.execute("ROLLBACK")
            raise
        self.announcements[number] = record
        self.publish_announcements()

    def receive_announcement(self, record):
        try:
            number = _integer(record["packet"]["round"], 0, self.round_limit, "announced round")
            if number in self.announcements:
                return
            self.rules.announcement(record)
        except (ValueError, KeyError, TypeError):
            return
        self.db.execute("INSERT INTO candidates VALUES (?, ?)", (number, canonical(record)))
        self.announcements[number] = record
        packet = record["packet"]
        self.proposals[packet["proposal"]] = record["body"]
        self.receive(packet)
        self.publish_announcements()

    def choose_proposal(self):
        ledger = self.rules.ledger
        pending = self.queue.pending()
        if isinstance(ledger, StandardNativeLedger) and ledger.committee_test:
            # A motion expires at its parent. Ordinary current-nonce transfers
            # remain admissible after a certified committee cutover.
            pending.sort(key=lambda item: item["body"]["kind"] != SOV_DYNAMIC_ROSTER_OPERATION)
        compute = ledger.compute_batch_policy
        if compute and pending and pending[0]["body"]["kind"] == "compute":
            from sovereign_compute.native import batchable, declared_fuel

            if batchable(pending[0]):
                selected, size, fuel = [], 2, 0
                for item in pending:
                    if not batchable(item):
                        continue
                    item_size = len(canonical(item)) + bool(selected)
                    item_fuel = declared_fuel(item["body"]["payload"])
                    if size + item_size > compute["bytes"] or fuel + item_fuel > compute["fuel"]:
                        if not selected:
                            break
                        continue
                    selected.append(item)
                    size += item_size
                    fuel += item_fuel
                    if len(selected) == compute["actions"]:
                        break
                if selected and len(selected) < compute["actions"] and monotonic() - self.started < compute["collect_ms"] / 1000:
                    return None
                while len(selected) > 1:
                    try:
                        proposal = self.store.prepare_live_block(selected)
                    except ValueError:
                        # Individually admitted intents may conflict when ordered.
                        selected = selected[:len(selected) // 2]
                        continue
                    commitment = self.rules.add(proposal)
                    self.proposals[commitment] = proposal
                    if self.rules.can_sign_proposal(self.keys, commitment):
                        return commitment
                    break
        if ledger.native_batch_limit > 1 and pending and pending[0]["body"]["kind"] == "transfer":
            transfers, size = [], 2
            for item in pending:
                if item["body"]["kind"] != "transfer":
                    continue
                size += len(canonical(item)) + 1
                if size > MAX_NATIVE_BATCH_BYTES:
                    break
                transfers.append(item)
                if len(transfers) == ledger.native_batch_limit:
                    break
            collecting = monotonic() - self.started < ledger.native_batch_collection_seconds
            if len(transfers) < ledger.native_batch_limit and collecting:
                return None
            proposal = self.store.prepare_live_block(transfers)
            commitment = self.rules.add(proposal)
            self.proposals[commitment] = proposal
            if self.rules.can_sign_proposal(self.keys, commitment):
                return commitment
        for intent in pending:
            try:
                proposal = self.store.prepare_live_block([intent])
            except certified_time.AwaitingElapsedSlot:
                continue
            commitment = self.rules.add(proposal)
            self.proposals[commitment] = proposal
            if self.rules.can_sign_proposal(self.keys, commitment):
                return commitment


class LiveNode(_Node):
    """Native valueless peer with local admission and no per-height plan files."""

    def __init__(self, identity, root, genesis, crypto, server, endpoints, *, fetch, governed=False, outages=(),
                 durable_floors=(), external_signing=False, certified_base=None, checkpoint_witnesses=(),
                 activation=None, committee_transport=None):
        standard = genesis.get("round_protocol") in NATIVE_ROUND_PROFILES
        self.sustained = genesis.get("round_protocol") == SUSTAINED_ROUND_PROFILE
        self.governed = governed or standard
        self.wire_enrolled = "networking" in genesis.get("evolution_registry", {}).get("active", {})
        self.outages = frozenset(outages)
        if (genesis.get("validator_capacity") == COMMITTEE_TEST_PROFILE) != (committee_transport is not None):
            raise LedgerError("live TEST committee rotation requires its pinned component transport")
        self.validate_intent = None if committee_transport is None else committee_transport.check_intent
        self.queue = self.requests = None
        super().__init__(identity, root, genesis, crypto, server, endpoints, fetch=fetch,
                         durable_floors=durable_floors, external_signing=external_signing,
                         certified_base=certified_base, checkpoint_witnesses=checkpoint_witnesses, activation=activation)
        try:
            if self.outages and (standard or not governed or self.outages - {*SUITES, REPLACEMENT}):
                raise LedgerError("a local disabled suite must be supported in governed valueless mode")
            self.store.outages = self.outages
            self.requests = ThreadPoolExecutor(max_workers=7, thread_name_prefix="live-peer-read")
            with _private_directory(self.node):
                pass
            self.queue = TransferQueue(self.node / "pending.sqlite3", self.ledger, governed=self.governed,
                                       validate_intent=self.validate_intent)
            self.publish_queue()
        except BaseException:
            self.close()
            raise

    def _activate(self):
        super()._activate()
        self.store.outages = self.outages

    def publish_queue(self):
        self.server.sealed["/transfer-intake"] = self.queue.broadcast()

    def _admit_local(self):
        pending = self.node / SUBMISSION_REQUEST
        replied = self.node / SUBMISSION_RECEIPT
        if not pending.exists():
            return
        ticket = None
        try:
            record = _object(_read_regular(pending, private=True), {"request", "envelope"}, "local intake request")
            ticket = record["request"]
            if (type(ticket) is not str or len(ticket) != 32
                    or any(digit not in "0123456789abcdef" for digit in ticket)):
                ticket = None
                raise LedgerError("invalid live admission request identity")
            # A crash can leave the request behind after the durable receipt was installed.
            prior = _read_regular(replied, private=True) if replied.exists() else {}
            if prior.get("request") != ticket:
                if not self.active:
                    raise LedgerError("local peer currently has no validator role")
                receipt = self.queue.admit(self.ledger, record["envelope"])
                self.publish_queue()
                write_json(replied, {"request": ticket, "receipt": receipt}, replace=True)
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            reason = str(error).encode("ascii", "replace").decode("ascii")[:256]
            write_json(replied, {"request": ticket, "receipt": {"accepted": False, "reason": reason}}, replace=True)
        with _private_directory(self.node) as directory_fd:
            os.unlink(SUBMISSION_REQUEST, dir_fd=directory_fd)
            os.fsync(directory_fd)

    def _start_round(self, rounds_path):
        self.store._check_signing_keys()
        if rounds_path.is_symlink():
            raise LedgerError("live round journal cannot be a symbolic link")
        self.db = sqlite3.connect(rounds_path, isolation_level=None)
        rounds_path.chmod(0o600)
        rules = LiveRoutes(self.ledger, governed=self.governed, outages=self.outages, validate_intent=self.validate_intent)
        peer_type = LivePeer
        if self.sustained:
            from .sustained_peer import SustainedPeer
            peer_type = getattr(self, "sustained_peer_type", SustainedPeer)
        self.peer = peer_type(self.identity, self.store, self.db, rules, self.server, self.queue, self._install_local)

    def _after_install(self):
        self._close_round()
        self.queue.prune(self.ledger)
        self.publish_queue()

    def _install_local(self, peer, native):
        if self.sustained:
            if peer.decision is None:
                return False
            fields = {name: value for name, value in peer.decision.items() if name != "announcement"}
            self._install({**fields, "format": SUSTAINED_SEAL_FORMAT, "anchor": peer.rules.anchor,
                           "native_block": native, "candidates": [native["body"]],
                           "lock_observations": []}, "local-quorum")
            return True
        proof = peer.finality
        number, commitment = proof["round"], proof["proposal"]
        proposal = peer.inbox.get(("proposal", number, commitment,
                                   leader(peer.roster, number, peer.rules.anchor["height"])))
        prevotes = peer.proof("prevote", number, commitment)
        timeouts = [peer.quorum("timeout", round_number) for round_number in range(number)]
        if not proposal or not prevotes or not all(timeouts):
            return False
        earlier = None if proposal["prior"] == -1 else peer.proof("prevote", proposal["prior"], commitment)
        if proposal["prior"] != -1 and earlier is None:
            return False
        # Prepared timeout routes are determined by certified parent state.
        self._install({
            "format": GOVERNED_SEAL_FORMAT if self.governed else SEAL_FORMAT,
            "anchor": peer.rules.anchor, "proposal": proposal, "timeouts": timeouts,
            "prior_prevotes": earlier, "prevotes": prevotes, "precommits": proof, "native_block": native,
            "candidates": [peer.proposals[commitment]], "lock_observations": [],
        }, "local-quorum")
        return True

    def _close_round(self):
        self.server.sealed.pop("/live-proposals", None)
        self.server.sealed.pop("/round-sync", None)
        self.server.sealed.pop("/direct-round", None)
        super()._close_round()

    def enable_framed(self, server, client, endpoints):
        from cryptogenesis import peer_wire
        from .distributed_peer import published_read
        if not self.wire_enrolled:
            return
        client.enable_framed()
        server.enable_framed(lambda: peer_wire.pin(self.ledger._state), lambda path: published_read(server, path))
        self.framed_fetch = lambda name, path, pin: client.fetch_framed(endpoints[name], path, pin)

    def _fetch_peers(self, identities, path):
        from cryptogenesis import peer_wire
        pin = peer_wire.pin(self.ledger._state) if self.wire_enrolled else None
        if pin is not None:
            if not hasattr(self, "framed_fetch"):
                raise LedgerError("admitted peer wire requires enrolled TLS support")
            return self.requests.map(lambda name: self.framed_fetch(name, path, pin), identities)
        return self.requests.map(lambda name: self.fetch(name, path), identities)

    def _certificate_neighbors(self):
        return tuple(name for name in sorted(self.endpoints) if name != self.identity)

    def poll(self):
        self._admit_local()
        if self.identity in self.ledger._state["retired_validators"]:
            return
        height = self.ledger.height + 1
        for seal in self._fetch_peers(self._certificate_neighbors(), f"/certified/{height}"):
            if seal is None:
                continue
            try:
                advanced = verify_certified(self.ledger, seal, witness_keys=self.checkpoint_witnesses)
            except (ValueError, TypeError, KeyError):
                continue
            self._install(seal, "peer-sync", advanced=advanced)
            self._after_install()
            return
        if not self.active:
            return

        announcements = []
        remote_peers = [name for name in sorted(self.ledger._state["validators"])
                        if name != self.identity and name in self.endpoints]
        for entries in self._fetch_peers(remote_peers, "/transfer-intake"):
            if type(entries) is list and len(entries) <= self.queue.limit:
                for item in entries:
                    try:
                        self.queue.admit(self.ledger, item)
                    except (ValueError, TypeError, KeyError):
                        continue
        if "evolution_registry" in self.ledger._state:
            from cryptogenesis.evolution_transitions import CONSENSUS_V2, uses
            from . import direct_round

            if uses(self.ledger._state, "consensus", CONSENSUS_V2):
                if self.external_signing:
                    raise LedgerError("direct quorum device custody requires separate qualification")
                if self.ledger.requires_certified_time:
                    from . import direct_timed_round

                    direct_timed_round.poll(self, remote_peers)
                else:
                    direct_round.poll(self, remote_peers)
                return
        frames = []
        if self.sustained:
            frames = (frame for frame in self._fetch_peers(remote_peers, "/round-sync") if type(frame) is dict)
            if not getattr(self, "stream_progress", False):
                frames = list(frames)
                announcements = [frame.get("announcement") for frame in frames]
        else:
            for updates in self._fetch_peers(remote_peers, "/live-proposals"):
                if type(updates) is list and len(updates) <= ROUND_LIMIT + 1:
                    announcements.extend(updates)
        self.publish_queue()
        if self.peer is None:
            rounds_path = self.node / f"round-{height}.sqlite3"
            if not self.queue.pending() and not rounds_path.exists() and not self._signed_activity(announcements):
                if not self.sustained or not getattr(self, "stream_progress", False):
                    return
                for frame in frames:
                    if self._signed_activity([frame.get("announcement")]):
                        frames = chain((frame,), frames)
                        break
                else:
                    return
            self._start_round(rounds_path)
        peer = self.peer
        if self.sustained:
            for frame in frames:
                peer.receive_progress(frame)
        else:
            for record in announcements:
                peer.receive_announcement(record)
            for messages in self._fetch_peers(remote_peers, "/messages"):
                if type(messages) is list and len(messages) <= 100:
                    for packet in messages:
                        peer.receive(packet)
        peer.consensus()
        peer.apply()
        if peer.completed:
            self._after_install()
        else:
            peer.publish()

    def _signed_activity(self, records):
        if records:
            rules = LiveRoutes(self.ledger, governed=self.governed, outages=self.outages)
            for record in records:
                try:
                    rules.announcement(record)
                except (ValueError, TypeError, KeyError):
                    continue
                return True
        return False

    def close(self):
        if self.requests is not None:
            self.requests.shutdown(cancel_futures=True)
            self.requests = None
        if self.queue is not None:
            self.queue.close()
            self.queue = None
        super().close()
