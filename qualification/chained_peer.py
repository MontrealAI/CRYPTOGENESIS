"""Advance the bounded valueless round peer through certified ledger heights."""

from contextlib import suppress
from pathlib import Path
import os
import sqlite3
from tempfile import TemporaryDirectory
from threading import Thread
import time

from cryptogenesis import archive
from cryptogenesis.codec import canonical
from cryptogenesis.crypto import OpenSSLCrypto
from cryptogenesis.ledger import Ledger, LedgerError, _integer, _object, block_id
from cryptogenesis.node import Store
from cryptogenesis.wallet import load_wallet, read_json, write_json
from qualification.distributed_peer import (
    ROUND_LIMIT, Peer, _Handler, _Server, check_packet, get_peer_value, leader, pull,
)
from qualification.round_transcript import _Rules


ROTATING = "validator-2"
SEAL_FORMAT = "cryptogenesis.chained-round-seal.v1"
FINAL_HEIGHT = 4
SOAK_HEIGHT = 12


def verify_seal(ledger, seal, candidates=None, *, rules=None):
    """Bind both certificate types to the exact certified pre-height state."""
    _object(seal, {"format", "anchor", "proposal", "timeouts", "prior_prevotes", "prevotes",
                   "precommits", "native_block"}, "chained round certificate")
    if seal["format"] != SEAL_FORMAT:
        raise LedgerError("unknown chained round certificate format")
    block = _object(seal["native_block"], {"body", "certificate"}, "native block")
    if rules is None:
        rules = _Rules.from_certified_parent(ledger, [block["body"]] if candidates is None else candidates)
    if canonical(seal["anchor"]) != canonical(rules.anchor):
        raise LedgerError("round certificate does not extend the certified parent and roster")
    proposal = seal["proposal"]
    check_packet(rules, proposal)
    number = _integer(proposal.get("round"), 0, ROUND_LIMIT, "proposal round")
    selected = block_id(block["body"])
    if proposal["kind"] != "proposal" or proposal["proposal"] != selected:
        raise LedgerError("the round proposal differs from the native block")
    earlier = seal["prior_prevotes"]
    if proposal["prior"] == -1:
        if earlier is not None:
            raise LedgerError("an unreferenced prior prevote proof was supplied")
    else:
        rules.verify(earlier)
        if (earlier["round"], earlier["phase"], earlier["proposal"]) != (
                proposal["prior"], "prevote", proposal["proposal"]
        ):
            raise LedgerError("prior prevote proof does not match the signed proposal")
    for name, phase in (("prevotes", "prevote"), ("precommits", "precommit")):
        proof = seal[name]
        rules.verify(proof)
        if (proof["round"], proof["phase"], proof["proposal"]) != (number, phase, selected):
            raise LedgerError("round proof is not for the selected proposal and phase")
    timeouts = seal["timeouts"]
    if type(timeouts) is not list or len(timeouts) != number:
        raise LedgerError("round certificate lacks the timeout progression")
    for expected, packets in enumerate(timeouts):
        if type(packets) is not list or len(packets) != ledger.quorum:
            raise LedgerError("timeout progression lacks a quorum")
        for packet in packets:
            check_packet(rules, packet)
            if packet["kind"] != "timeout" or packet["round"] != expected:
                raise LedgerError("timeout proof is out of sequence")
        if len({packet["validator"] for packet in packets}) != ledger.quorum:
            raise LedgerError("timeout proof must have distinct validators")
    staged = ledger.fork()
    staged.commit(block)
    if staged.tip != selected:
        raise LedgerError("native certificate and round finality do not identify the same block")
    return staged


class ChainPeer:
    def __init__(self, identity, node, genesis, schedule, server):
        self.identity, self.node, self.genesis, self.schedule = identity, node, genesis, schedule
        self.server = server
        self.backend = OpenSSLCrypto()
        self.ledger = Ledger(genesis, crypto=self.backend)
        if type(schedule) is not list or len(schedule) not in (FINAL_HEIGHT, SOAK_HEIGHT):
            raise LedgerError("the chained fixture requires four or twelve preauthorized intents")
        self.terminal_height = len(schedule)
        self.seals = {}
        self.sources = {}
        self.db = None
        self.peer = None
        self.status = node / "status.json"
        self.store_path = node / "validated"
        self.store = Store(self.store_path, genesis, crypto=self.backend)
        try:
            if (identity in genesis["validators"] or identity in self.store.ledger.state["validators"]
                    or identity in self.store.ledger.state["retired_validators"]):
                self.activate()
            for height in range(1, self.terminal_height + 1):
                path = self.seal_path(height)
                if not path.exists():
                    if any(self.seal_path(later).exists() for later in range(height + 1, self.terminal_height + 1)):
                        raise LedgerError("durable round certificates must form a contiguous prefix")
                    break
                item = read_json(path)
                _object(item, {"source", "seal"}, "durable chained certificate")
                if item["source"] not in ("local-quorum", "peer-sync"):
                    raise LedgerError("unknown durable certificate source")
                self.accept(item["seal"], item["source"], durable=True)
            if self.store.ledger.height > self.ledger.height:
                raise LedgerError("native store lacks its matching durable round certificates")
            self.initial_height = self.ledger.height
            self.report()
        except BaseException:
            self.store.close()
            raise

    def resolve_wallet(self, policy, retired):
        version = policy["version"]
        filename = "wallet.json" if version == 1 else f"wallet.v{version}.json"
        keys = load_wallet(self.node / filename, self.backend)
        if {algorithm: key.public_key for algorithm, key in keys.items()} != policy["keys"]:
            raise LedgerError("staged wallet differs from the currently certified validator policy")
        return keys

    def activate(self):
        self.store.close()
        self.store = Store(self.store_path, self.genesis, validator=self.identity,
                           crypto=self.backend, wallet_resolver=self.resolve_wallet)

    def seal_path(self, height):
        return self.node / "certificates" / f"{height}.json"

    def proposals(self):
        return [self.ledger.prepare_block([self.schedule[self.ledger.height]])]

    def accept(self, seal, source, *, durable=False):
        advanced = verify_seal(self.ledger, seal, self.proposals())
        self._install_certified(seal, advanced, source, durable=durable)

    def _install_certified(self, seal, advanced, source, *, durable=False):
        height = advanced.height
        native = seal["native_block"]
        block_data = canonical(seal)
        if not durable:
            write_json(self.seal_path(height), {"source": source, "seal": seal})
        self.seals[height] = seal
        if self.store.ledger.height < height:
            if self.store.validator is not None:
                self.store.commit(native)
            elif self.identity in advanced.state["validators"]:
                # The entrant has no signer store until it verifies the entire
                # prefix supplied by existing peers and its certified keys.
                keys = self.resolve_wallet(advanced.state["validators"][self.identity],
                                           advanced.state["retired_families"])
                with TemporaryDirectory(dir=self.node) as prefix:
                    path = Path(prefix) / "ledger.jsonl"
                    archive.write_archive(path, self.genesis,
                                          [entry["native_block"] for entry in self.seals.values()])
                    self.store.install_member(self.identity, path, advanced.tip, keys)
                self.activate()
        if self.store.ledger.height >= height and self.store.block(height) != native:
            raise LedgerError("persisted native block and round certificate differ")
        self.ledger = advanced
        self.sources[height] = source
        self.server.sealed[f"/certified/{height}"] = block_data
        if not durable:
            self.report()

    def install_local(self, peer, native):
        precommits = peer.finality
        number, value = precommits["round"], precommits["proposal"]
        prevotes = peer.proof("prevote", number, value)
        proposal = peer.inbox.get(("proposal", number, value, leader(peer.roster, number, self.ledger.height + 1)))
        timeouts = [peer.quorum("timeout", prior) for prior in range(number)]
        if prevotes is None or proposal is None or any(not proof for proof in timeouts):
            return False
        earlier = None
        if proposal["prior"] >= 0:
            earlier = peer.proof("prevote", proposal["prior"], value)
            if earlier is None:
                return False
        seal = {"format": SEAL_FORMAT, "anchor": peer.rules.anchor, "proposal": proposal,
                "timeouts": timeouts, "prior_prevotes": earlier, "prevotes": prevotes,
                "precommits": precommits, "native_block": native}
        self.accept(seal, "local-quorum")
        return True

    def report(self):
        state = self.ledger.state
        write_json(self.status, {"pid": os.getpid(), "identity": self.identity, "height": self.ledger.height,
                                 "store_height": self.store.ledger.height, "epoch": state["epoch"],
                                 "tip": self.ledger.tip, "initial_height": self.initial_height,
                                 "sources": {str(height): source for height, source in self.sources.items()},
                                 "active": self.identity in state["validators"],
                                 "balances": {name: account["balance"] for name, account in state["accounts"].items()}},
                   replace=True)

    def begin_height(self):
        self.close_round()
        proposals = self.proposals()
        rules = _Rules.from_certified_parent(self.ledger, proposals)
        self.store._check_signing_keys()
        path = self.node / f"round-{rules.anchor['height']}.sqlite3"
        if path.is_symlink():
            raise LedgerError("round journal cannot be a symbolic link")
        self.db = sqlite3.connect(path, isolation_level=None)
        path.chmod(0o600)
        self.peer = Peer(self.identity, self.store, self.db, rules, proposals, self.store.keys,
                         self.server, None, install=self.install_local)

    def close_round(self):
        if self.db is not None:
            self.db.close()
            self.db = None
        self.peer = None
        self.server.wire = b"[]"

    def poll(self, endpoints):
        if self.ledger.height == self.terminal_height or self.identity in self.ledger.state["retired_validators"]:
            self.close_round()
            return
        # Stop the selected signer after the rotation commits. On process
        # restart its durable prefix is already at the new key epoch.
        if self.identity == ROTATING and self.initial_height < 3 <= self.ledger.height:
            self.close_round()
            return
        height = self.ledger.height + 1
        for name, port in endpoints.items():
            if name == self.identity:
                continue
            sealed = get_peer_value(port, f"/certified/{height}")
            if sealed is not None:
                # Verify untrusted read-only data before touching signer state.
                try:
                    advanced = verify_seal(self.ledger, sealed, self.proposals())
                except (ValueError, KeyError, TypeError):
                    continue
                self._install_certified(sealed, advanced, "peer-sync")
                self.close_round()
                return
        state = self.ledger.state
        if self.identity not in state["validators"]:
            return
        if self.peer is None:
            self.begin_height()
        for name in self.peer.roster:
            if name != self.identity:
                for packet in pull(endpoints[name]):
                    self.peer.receive(packet)
        self.peer.consensus()
        self.peer.apply()
        if self.peer.completed:
            self.close_round()
        else:
            self.peer.publish()

    def close(self):
        self.close_round()
        self.store.close()


def run_chained_peer(identity, reservation, endpoints, genesis, schedule, root, scenario, ready, start, stopped):
    server = _Server(reservation.getsockname(), _Handler, bind_and_activate=False)
    server.socket.close()
    server.socket = reservation
    server.server_activate()
    server.wire, server.sealed = b"[]", {}
    thread = Thread(target=server.serve_forever, daemon=True, kwargs={"poll_interval": 0.05})
    thread.start()
    peer = None
    try:
        if scenario != "chained":
            raise LedgerError("unknown chained peer qualification scenario")
        peer = ChainPeer(identity, Path(root) / identity, genesis, schedule, server)
        ready.value = 1
        deadline = time.monotonic() + 20
        while not start.value:
            if stopped.value:
                return
            if time.monotonic() >= deadline:
                raise LedgerError("chained fixture startup exceeded its time budget")
            time.sleep(0.025)
        while not stopped.value:
            peer.poll(endpoints)
            time.sleep(0.035)
    finally:
        with suppress(OSError):
            server.shutdown()
            server.server_close()
        if peer is not None:
            peer.close()
