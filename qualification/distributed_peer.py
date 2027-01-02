"""Fixed-height, fixed-roster dual-PQ peer for the valueless round experiment."""

from contextlib import suppress
from http.client import HTTPConnection, HTTPException
from http.server import BaseHTTPRequestHandler, HTTPServer
import os
from pathlib import Path
import sqlite3
from threading import Thread
import time

from cryptogenesis import certified_time
from cryptogenesis.codec import MAX_BYTES, canonical, loads
from cryptogenesis.crypto import OpenSSLCrypto
from cryptogenesis.ledger import LedgerError, _integer, _object, block_id
from cryptogenesis.node import Store
from cryptogenesis.wallet import load_wallet, write_json
from qualification.round_transcript import DOMAIN, PHASES, _Rules, _Signer


ROUND_LIMIT = 6
ROUND_WAIT = 2.7
LEADER_WAIT = 0.65
PACEMAKER_DOMAIN = b"CRYPTOGENESIS/round-peer/research/v1\x00"
FIELDS = {
    "proposal": {"kind", "validator", "round", "proposal", "prior", "signatures"},
    "prevote": {"kind", "validator", "round", "proposal", "signatures"},
    "precommit": {"kind", "validator", "round", "proposal", "signatures"},
    "timeout": {"kind", "validator", "round", "signatures"},
    "application": {"kind", "validator", "proposal", "signatures"},
}


def signed_message(rules, packet):
    kind = packet["kind"]
    if kind in PHASES:
        return DOMAIN + canonical(rules.body(packet["round"], kind, packet["proposal"]))
    return PACEMAKER_DOMAIN + canonical({
        **rules.anchor, **{key: value for key, value in packet.items() if key != "signatures"},
    })


def leader(roster, number, height=1):
    return roster[(height - 1 + number) % len(roster)]


def check_packet(rules, packet, proposals=None):
    _object(packet, label="peer packet")
    kind = packet.get("kind")
    if type(kind) is not str or kind not in FIELDS:
        raise LedgerError("unknown peer packet kind")
    _object(packet, FIELDS[kind], "peer packet")
    validator = packet["validator"]
    if type(validator) is not str or validator not in rules.state["validators"]:
        raise LedgerError("peer packet identity is outside the pinned roster")
    if kind == "application":
        commitment = packet["proposal"]
        if proposals is None or type(commitment) is not str or commitment not in proposals:
            raise LedgerError("native vote does not identify a pinned candidate")
        rules.ledger.validate_vote(proposals[commitment], {
            "validator": validator, "block_id": commitment, "signatures": packet["signatures"],
        })
        return
    number = _integer(packet["round"], 0, getattr(rules, "round_limit", ROUND_LIMIT), "peer round")
    if kind == "proposal":
        if (validator != leader(tuple(sorted(rules.state["validators"])), number, rules.anchor["height"])
                or packet["proposal"] not in rules.proposals):
            raise LedgerError("proposal signer or commitment is outside its round")
        _integer(packet["prior"], -1, number - 1, "proposal proof round")
    rules.authorize_packet(packet, signed_message(rules, packet))


def verify_timeout(rules, number, proof):
    if type(proof) is not list or len(proof) != rules.ledger.quorum:
        raise LedgerError("timeout progression lacks a quorum")
    for packet in proof:
        check_packet(rules, packet)
        if packet["kind"] != "timeout" or packet["round"] != number:
            raise LedgerError("timeout proof is out of sequence")
    if len({packet["validator"] for packet in proof}) != rules.ledger.quorum:
        raise LedgerError("timeout proof must have distinct validators")


def published_read(server, path):
    """Read one previously published peer value through either authenticated transport."""
    if path == "/messages":
        return server.wire
    wire = getattr(server, "sealed", {}).get(path)
    if wire is None and hasattr(server, "read_seal"):
        return server.read_seal(path)
    return wire


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        wire = published_read(self.server, self.path)
        with suppress(BrokenPipeError, ConnectionResetError, TimeoutError):
            self.send_response(404 if wire is None else 200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(0 if wire is None else len(wire)))
            self.end_headers()
            if wire is not None:
                self.wfile.write(wire)


class _Server(HTTPServer):
    def get_request(self):
        accepted, address = super().get_request()
        accepted.settimeout(0.3)
        return accepted, address


def get_peer_value(port, path):
    """The fixture uses private loopback endpoints and signed public messages."""
    connection = HTTPConnection("127.0.0.1", port, timeout=0.22)
    try:
        connection.request("GET", path)
        response = connection.getresponse()
        if response.status == 200:
            return loads(response.read(MAX_BYTES + 1))
    except (OSError, HTTPException, ValueError):
        pass
    finally:
        connection.close()


def pull(port):
    value = get_peer_value(port, "/messages")
    return value if type(value) is list and len(value) <= 100 else []


class Peer:
    round_limit = ROUND_LIMIT

    def __init__(self, identity, store, db, rules, proposals, keys, server, result, *,
                 install=None, round_wait=ROUND_WAIT):
        self.identity, self.store, self.db = identity, store, db
        self.rules, self.keys, self.server = rules, keys, server
        self.result = result
        self.install = install
        self.round_wait = round_wait
        self.roster = tuple(sorted(self.rules.state["validators"]))
        self.majority = self.rules.ledger.quorum
        self.proposals = dict(zip(rules.proposals, proposals, strict=True))
        self.signer = _Signer(db, rules, identity, keys)
        self.inbox = {}
        self.own = {}
        self.timeout_quorums = {}
        self.finality = None
        self.completed = False
        db.execute("CREATE TABLE IF NOT EXISTS peer_state (name TEXT PRIMARY KEY, record BLOB NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS peer_outbox (name TEXT PRIMARY KEY, record BLOB NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS peer_timeouts (number INTEGER PRIMARY KEY, proof BLOB NOT NULL)")
        tip = db.execute("SELECT record FROM peer_state WHERE name='round'").fetchone()
        self.round_limit = getattr(rules, "round_limit", ROUND_LIMIT)
        self.number = _integer(tip[0], 0, self.round_limit, "saved peer round") if tip else 0
        self.started = time.monotonic()
        self.initial_round = self.number
        self.reopened_lock = self.lock()
        for (record,) in db.execute("SELECT record FROM peer_outbox"):
            self.remember_own(loads(record))
        for number, phase, proposal, signatures in db.execute("SELECT * FROM votes"):
            self.remember_own(self.vote_packet(PHASES[phase], number, proposal, loads(signatures)))
        for number, encoded in db.execute("SELECT number, proof FROM peer_timeouts ORDER BY number"):
            self._load_timeout(number, loads(encoded))
        final = db.execute("SELECT record FROM peer_state WHERE name='finality'").fetchone()
        if final is not None:
            self.finality = loads(final[0])
            if self.finality["phase"] != "precommit":
                raise LedgerError("persisted finality must be a precommit quorum")
            rules.verify(self.finality)
            for name, signatures in self.finality["signatures"].items():
                packet = {key: self.finality[key] for key in ("round", "proposal")}
                packet.update(kind="precommit", validator=name, signatures=signatures)
                self.inbox[self.index(packet)] = packet
        self.publish()

    @staticmethod
    def index(packet):
        return packet["kind"], packet.get("round"), packet.get("proposal"), packet["validator"]

    def _load_timeout(self, number, proof):
        _integer(number, 0, self.number - 1, "retained timeout round")
        if type(proof) is not list or len(proof) != self.majority:
            raise LedgerError("retained timeout evidence requires a quorum")
        for packet in proof:
            if type(packet) is not dict or packet.get("kind") != "timeout" or packet.get("round") != number:
                raise LedgerError("retained timeout evidence belongs to another round or packet kind")
            check_packet(self.rules, packet)
        if len({packet["validator"] for packet in proof}) != self.majority:
            raise LedgerError("retained timeout evidence requires distinct validators")
        self.timeout_quorums[number] = proof
        for packet in proof:
            self.inbox.setdefault(self.index(packet), packet)

    def receive(self, packet):
        if type(packet) is not dict:
            return
        try:
            identity = self.index(packet)
            if identity in self.inbox:
                return
            check_packet(self.rules, packet, self.proposals)
        except (ValueError, KeyError, TypeError):
            return
        self.inbox[identity] = packet
        number = packet.get("round")
        if packet["kind"] == "timeout" and number < self.number and number not in self.timeout_quorums:
            # Legacy journals can backfill once all distinct authenticated votes return.
            proof = self.quorum("timeout", number)
            if proof:
                with self.db:
                    self.db.execute("INSERT INTO peer_timeouts VALUES (?, ?)", (number, canonical(proof)))
                self.timeout_quorums[number] = proof

    def remember_own(self, packet):
        check_packet(self.rules, packet, self.proposals)
        if packet["validator"] != self.identity:
            raise LedgerError("journal packet belongs to another validator")
        self.inbox[self.index(packet)] = packet
        self.own[packet["kind"], packet.get("round")] = packet

    def send(self, kind, **fields):
        key = (kind, fields.get("round"))
        if key in self.own:
            return
        packet = {"kind": kind, "validator": self.identity, **fields}
        if kind != "application":
            signatures = self.rules.sign_packet(self.keys, packet, signed_message(self.rules, packet))
            if signatures is None:
                return
            packet["signatures"] = signatures
        check_packet(self.rules, packet, self.proposals)
        self.record_outbox(packet)
        self.inbox[self.index(packet)] = packet
        self.own[key] = packet

    def record_outbox(self, packet):
        key = f"{packet['kind']}/{packet.get('round')}"
        self.db.execute("INSERT INTO peer_outbox VALUES (?, ?)", (key, canonical(packet)))

    def choose_proposal(self):
        if self.rules.proposals:
            preferred = self.rules.proposals[min(len(self.rules.proposals) - 1, self.number)]
            return next((choice for choice in (preferred, *self.rules.proposals)
                         if self.rules.can_sign_proposal(self.keys, choice)), None)

    def vote_packet(self, phase, number, proposal, signatures):
        return {**self.rules.vote_packet(self.identity, number, phase, proposal), "signatures": signatures}

    def cast(self, phase, proposal, proof=None):
        key = (phase, self.number)
        if key not in self.own and self.rules.can_sign_proposal(self.keys, proposal):
            if proposal in self.proposals and self.rules.ledger.requires_certified_time:
                try:
                    certified_time.check_vote(self.rules.ledger, self.proposals[proposal], self.store.live_clock)
                except LedgerError:
                    return
            signatures = self.signer.vote(self.number, phase, proposal, proof)
            self.remember_own(self.vote_packet(phase, self.number, proposal, signatures))

    def lock(self):
        return self.db.execute(
            "SELECT number, proposal, signatures FROM votes WHERE phase=1 ORDER BY number DESC LIMIT 1"
        ).fetchone()

    def quorum(self, phase, number, proposal=None):
        if phase == "timeout" and proposal is None and number in self.timeout_quorums:
            return self.timeout_quorums[number]
        members = {v: p for (k, n, c, v), p in self.inbox.items() if (k, n, c) == (phase, number, proposal)}
        return [members[validator] for validator in sorted(members)[:self.majority]] if len(members) >= self.majority else []

    def proof(self, phase, number, proposal):
        votes = self.quorum(phase, number, proposal)
        if votes:
            return {"round": number, "phase": phase, "proposal": proposal,
                    "signatures": {vote["validator"]: vote["signatures"] for vote in votes}}

    def highest_prevote(self, ceiling):
        for number in range(ceiling, -1, -1):
            for commitment in self.rules.proposals:
                proof = self.proof("prevote", number, commitment)
                if proof:
                    return proof

    def publish(self):
        # A returning validator can receive prior-round proof fragments directly
        # from another member. The packet keeps its original signer's identity.
        packets = {self.index(item): item for item in self.own.values()}
        for proof in self.timeout_quorums.values():
            for item in proof:
                packets[self.index(item)] = item
        proof = self.highest_prevote(self.number)
        if proof:
            for item in self.quorum("prevote", proof["round"], proof["proposal"]):
                packets[self.index(item)] = item
        if self.finality:
            commitment = self.finality["proposal"]
            for item in self.quorum("precommit", self.finality["round"], commitment):
                packets[self.index(item)] = item
            for item in self.quorum("application", None, commitment):
                packets[self.index(item)] = item
        self.server.wire = canonical(list(packets.values()))

    def _advance(self, proof):
        next_round = self.number + 1
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self.db.execute("INSERT INTO peer_timeouts VALUES (?, ?)", (self.number, canonical(proof)))
            self.db.execute("INSERT OR REPLACE INTO peer_state VALUES ('round', ?)", (next_round,))
        self.timeout_quorums[self.number] = proof
        self.number = next_round
        self.started = time.monotonic()

    def _decision_positions(self):
        # A proof can exist only where at least one authenticated precommit
        # packet was retained.  Sustained rounds can reach MAX_INT-1, so
        # scanning every possible round prevents ordinary finality at round 0.
        # Preserve the former round-major/candidate-minor order, including
        # stale retained rounds, to keep conflicting-proof selection identical.
        order = {commitment: index for index, commitment in enumerate(self.rules.proposals)}
        observed = {(number, commitment) for kind, number, commitment, validator in self.inbox
                    if (kind == "precommit" and type(number) is int
                        and 0 <= number <= self.round_limit and commitment in order
                        and validator in self.rules.state["validators"])}
        return iter(sorted(observed, key=lambda item: (item[0], order[item[1]])))

    def _remember_finality(self, proof):
        self.rules.verify(proof)
        self.db.execute("INSERT INTO peer_state VALUES ('finality', ?)", (canonical(proof),))
        self.finality = proof

    def _pace(self):
        if self.number < self.round_limit:
            timeouts = self.quorum("timeout", self.number)
            if timeouts:
                self._advance(timeouts)

    def _deadline(self):
        return self.round_wait

    def consensus(self):
        if self.finality is not None:
            return
        decisions = {}
        for number, commitment in self._decision_positions():
            proof = self.proof("precommit", number, commitment)
            if proof:
                decisions[commitment] = proof
        if len(decisions) > 1:
            raise LedgerError("conflicting research finality proofs require a halt")
        if decisions:
            self._remember_finality(next(iter(decisions.values())))
            return

        self._pace()
        next_leader = leader(self.roster, self.number, self.rules.anchor["height"])
        elapsed = time.monotonic() - self.started
        if next_leader == self.identity and elapsed >= LEADER_WAIT and ("proposal", self.number) not in self.own:
            prior = self.highest_prevote(self.number - 1)
            if prior:
                self.send("proposal", round=self.number, proposal=prior["proposal"], prior=prior["round"])
            else:
                choice = self.choose_proposal()
                if choice is not None:
                    self.send("proposal", round=self.number, proposal=choice, prior=-1)

        for commitment in self.rules.proposals:
            proposal = self.inbox.get(("proposal", self.number, commitment, next_leader))
            if proposal is None:
                continue
            earlier = None
            if proposal["prior"] != -1:
                earlier = self.proof("prevote", proposal["prior"], commitment)
                if earlier is None:
                    continue
            frozen = self.lock()
            if frozen is None or frozen[1] == commitment or earlier and earlier["round"] >= frozen[0]:
                self.cast("prevote", commitment, earlier)
            proof = self.proof("prevote", self.number, commitment)
            if proof:
                self.cast("precommit", commitment, proof)
            break
        if elapsed >= self._deadline():
            self.send("timeout", round=self.number)

    def apply(self):
        if self.finality is None or self.completed:
            return
        commitment = self.finality["proposal"]
        body = self.proposals[commitment]
        height = self.rules.anchor["height"]
        if self.store.ledger.height == height - 1:
            if ("application", None) not in self.own and self.rules.can_sign_proposal(self.keys, commitment):
                own_vote = self.store.vote(body)
                self.send("application", proposal=commitment, signatures=own_vote["signatures"])
            votes = self.quorum("application", None, commitment)
            if not votes:
                return
            block = {"body": body, "certificate": {item["validator"]: item["signatures"] for item in votes}}
            if self.install is None:
                self.store.commit(block)
            elif not self.install(self, block):
                return
        block = self.store.block(height)
        if block_id(block["body"]) != commitment:
            raise LedgerError("the native commit and round proof disagree")
        if self.result is not None:
            self.write_receipt(block)
        self.completed = True

    def write_receipt(self, block):
        reloaded = None
        if self.reopened_lock is not None:
            number, proposal, signatures = self.reopened_lock
            reloaded = self.vote_packet("precommit", number, proposal, loads(signatures))
        write_json(self.result, {
            "pid": os.getpid(), "validator": self.identity, "initial_round": self.initial_round,
            "reloaded_lock": reloaded, "finality": self.finality, "native_block": block,
            "timeout_proofs": [self.quorum("timeout", number) for number in range(self.finality["round"])],
            "balance": {owner: entry["balance"] for owner, entry in self.store.ledger.state["accounts"].items()},
        }, replace=True)


def _delivered(peer, packet, scenario):
    """Only the reproducible transport filter controls arrival of authentic messages."""
    if scenario == "split-lock" and peer.number < 2 and type(packet) is dict and packet.get("kind") == "prevote":
        number = packet.get("round")
        if type(number) is int and number in (0, 1):
            return peer.identity == peer.roster[number]
    return True


def run_peer(identity, reservation, endpoints, genesis, proposals, root, scenario, ready, start, stopped):
    node = Path(root) / identity
    crypto = OpenSSLCrypto()
    keys = load_wallet(node / "wallet.json", crypto)
    rules = _Rules(genesis, proposals, crypto, validator_count=len(endpoints))
    store = Store(node, genesis, validator=identity, keys=keys, crypto=crypto)
    server = _Server(reservation.getsockname(), _Handler, bind_and_activate=False)
    server.socket.close()
    server.socket = reservation
    server.server_activate()
    server.wire = b"[]"
    db = sqlite3.connect(node / "round.sqlite3", isolation_level=None)
    (node / "round.sqlite3").chmod(0o600)
    thread = Thread(target=server.serve_forever, daemon=True, kwargs={"poll_interval": 0.05})
    thread.start()
    try:
        peer = Peer(identity, store, db, rules, proposals, keys, server, node / "receipt.json")
        ready.value = 1
        deadline = time.monotonic() + 20
        while not start.value:
            if stopped.value:
                return
            if time.monotonic() >= deadline:
                raise LedgerError("peer fixture startup exceeded its time budget")
            time.sleep(0.025)
        peer.started = time.monotonic()
        reachable = peer.roster[:peer.majority]
        while not stopped.value:
            if scenario == "split-lock" and peer.number >= 2 and identity not in reachable:
                time.sleep(0.05)
                continue
            for remote, port in endpoints.items():
                if remote == identity or scenario == "split-lock" and peer.number >= 2 and remote not in reachable:
                    continue
                for packet in pull(port):
                    if _delivered(peer, packet, scenario):
                        peer.receive(packet)
            peer.consensus()
            peer.apply()
            peer.publish()
            time.sleep(0.035)
    finally:
        server.shutdown()
        server.server_close()
        db.close()
        store.close()
