"""Exercise a research-only, fixed-roster round transcript with disposable PQ keys."""

from argparse import ArgumentParser
from contextlib import ExitStack, closing
from copy import deepcopy
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

from cryptogenesis.codec import canonical, digest, loads
from cryptogenesis.crypto import OpenSSLCrypto
from cryptogenesis.ledger import (
    EXPANDABLE_VALIDATOR_LIMIT, Ledger, LedgerError, PQ_ONLY_ALGORITHMS, PQ_ONLY_LAUNCH_PROFILE,
    _integer, _object, block_id, block_message, envelope, make_genesis, make_policy, tx_message,
)
from cryptogenesis.wallet import new_keys, read_json, sign_message, write_json


FORMAT = "cryptogenesis.round-transcript-research.v1"
DOMAIN = b"CRYPTOGENESIS/round-transcript/research/v1\x00"
PHASES = ("prevote", "precommit")


class _Rules:
    profile = PQ_ONLY_LAUNCH_PROFILE

    def __init__(self, genesis, proposals, crypto, *, validator_count=4):
        self._configure(Ledger(genesis, crypto=crypto), proposals, validator_count, (2,))

    @classmethod
    def from_certified_parent(cls, ledger, proposals):
        rules = cls.__new__(cls)
        rules._configure(ledger, proposals, ledger.validator_count, (1,))
        return rules

    def _configure(self, ledger, proposals, validator_count, proposal_counts):
        self.ledger = ledger
        self.state = {name: deepcopy(ledger._state[name]) for name in
                      ("validators", "retired_families", "epoch", "admitted_reserves") if name in ledger._state}
        supported = (range(4, EXPANDABLE_VALIDATOR_LIMIT + 1)
                     if ledger.expandable_validator_roster else (4, 7))
        if (self.ledger.validator_count != validator_count or validator_count not in supported
                or self.ledger.genesis.get("launch_profile") != self.profile
                or type(proposals) is not list or len(proposals) not in proposal_counts):
            raise LedgerError("the transcript requires its admitted PQ-only validator roster")
        for proposal in proposals:
            self.ledger.validate_proposal(proposal)
        self.proposals = tuple(block_id(proposal) for proposal in proposals)
        if len(set(self.proposals)) != len(proposals):
            raise LedgerError("fixture proposals must be distinct")
        self.anchor = {
            "chain_id": self.ledger.chain_id, "height": self.ledger.height + 1,
            "parent": self.ledger.tip, "epoch": self.state["epoch"],
            "roster": digest("research-round-roster-v1", {
                "validators": self.state["validators"], "retired_families": self.state["retired_families"],
            }),
        }

    def body(self, number, phase, proposal):
        _integer(number, label="round")
        if phase not in PHASES or proposal not in self.proposals:
            raise LedgerError("invalid fixture phase or proposal commitment")
        return {**self.anchor, "round": number, "phase": phase, "proposal": proposal}

    def verify(self, proof):
        _object(proof, {"round", "phase", "proposal", "signatures"}, "round proof")
        body = self.body(proof["round"], proof["phase"], proof["proposal"])
        self.ledger._quorum(self.state, proof["signatures"], DOMAIN + canonical(body))

    def authorize(self, validator, signatures, message):
        self.ledger._authorize(self.state["validators"][validator], signatures, message,
                               self.state["retired_families"], all_keys=True)

    def authorize_packet(self, packet, message):
        self.authorize(packet["validator"], packet["signatures"], message)

    def sign_packet(self, keys, packet, message):
        return sign_message(self.ledger.crypto, keys, message)

    def can_sign_proposal(self, keys, proposal):
        return True

    def vote_packet(self, validator, number, phase, proposal):
        return {"kind": phase, "validator": validator, "round": number, "proposal": proposal}


class _Signer:
    """SQLite transcript fixture. Each committed precommit is a durable lock."""

    def __init__(self, database, rules, validator, keys):
        self.database, self.rules, self.validator, self.keys = database, rules, validator, keys
        self.database.execute("PRAGMA synchronous=FULL")
        with self.database:
            self.database.execute("BEGIN IMMEDIATE")
            self.database.execute("CREATE TABLE IF NOT EXISTS anchor (id INTEGER PRIMARY KEY, data BLOB NOT NULL)")
            self.database.execute("""CREATE TABLE IF NOT EXISTS votes (
                number INTEGER, phase INTEGER, proposal TEXT NOT NULL, signatures BLOB NOT NULL,
                PRIMARY KEY (number, phase))""")
            anchor = canonical({"fixture": rules.anchor, "validator": validator})
            self.database.execute("INSERT OR IGNORE INTO anchor VALUES (1, ?)", (anchor,))
            if self.database.execute("SELECT data FROM anchor WHERE id=1").fetchone() != (anchor,):
                raise LedgerError("round journal belongs to another fixture or validator")
            for number, phase, proposal, signatures in self.database.execute("SELECT * FROM votes"):
                if phase not in (0, 1):
                    raise LedgerError("invalid stored round phase")
                body = self.rules.body(number, PHASES[phase], proposal)
                packet = self.rules.vote_packet(validator, number, PHASES[phase], proposal)
                self.rules.authorize_packet({**packet, "signatures": loads(signatures)}, DOMAIN + canonical(body))

    def vote(self, number, phase, proposal, proof=None):
        message = DOMAIN + canonical(self.rules.body(number, phase, proposal))
        phase_index = PHASES.index(phase)
        with self.database:
            self.database.execute("BEGIN IMMEDIATE")
            latest = self.database.execute(
                "SELECT number, phase FROM votes ORDER BY number DESC, phase DESC LIMIT 1"
            ).fetchone()
            if latest is not None and number < latest[0]:
                raise LedgerError("round precedes the durable signer position")
            existing = self.database.execute(
                "SELECT proposal, signatures FROM votes WHERE number=? AND phase=?", (number, phase_index)
            ).fetchone()
            if existing is not None:
                if existing[0] != proposal:
                    raise LedgerError("the phase already has a durable vote")
                return loads(existing[1])
            if latest is not None and (number, phase_index) < latest:
                raise LedgerError("phase precedes the durable signer position")

            lock = self.database.execute(
                "SELECT number, proposal FROM votes WHERE phase=1 ORDER BY number DESC LIMIT 1"
            ).fetchone()
            if phase == "precommit":
                self._require_prevote_proof(proof, proposal, number, number)
            elif lock is not None and lock[1] != proposal:
                self._require_prevote_proof(proof, proposal, lock[0], number - 1)
            packet = self.rules.vote_packet(self.validator, number, phase, proposal)
            signatures = self.rules.sign_packet(self.keys, packet, message)
            if signatures is None:
                raise LedgerError("the selected signing route is unavailable")
            self.rules.authorize_packet({**packet, "signatures": signatures}, message)
            self.database.execute("INSERT INTO votes VALUES (?, ?, ?, ?)",
                                  (number, phase_index, proposal, canonical(signatures)))
        return signatures

    def _require_prevote_proof(self, proof, proposal, first, last):
        if proof is None:
            raise LedgerError("a prevote quorum for the proposal is required")
        self.rules.verify(proof)
        if (proof["phase"] != "prevote" or proof["proposal"] != proposal
                or not first <= proof["round"] <= last):
            raise LedgerError("prevote quorum does not match the required proposal and round")


def _quorum(signers, number, phase, proposal, proof=None):
    return {"round": number, "phase": phase, "proposal": proposal, "signatures": {
        signer.validator: signer.vote(number, phase, proposal, proof) for signer in signers
    }}


def _fixture(crypto, validator_count=4):
    accounts = {name: new_keys(crypto, PQ_ONLY_ALGORITHMS) for name in ("alice", "bob")}
    wallets = {f"validator-{index}": new_keys(crypto, PQ_ONLY_ALGORITHMS)
               for index in range(1, validator_count + 1)}
    genesis = make_genesis(
        {name: {"policy": make_policy(keys.values()), "balance": 1000 if name == "alice" else 0}
         for name, keys in accounts.items()},
        {name: make_policy(keys.values()) for name, keys in wallets.items()}, pq_only=True,
    )
    ledger = Ledger(genesis, crypto=crypto)
    proposals = []
    for amount in (17, 23):
        transaction = ledger.transaction("transfer", "alice", {"to": "bob", "amount": amount})
        signatures = sign_message(crypto, accounts["alice"], tx_message(transaction))
        proposals.append(ledger.prepare_block([envelope(transaction, signatures)]))
    return genesis, proposals, wallets


def verify_bundle(bundle, crypto=None):
    """Recheck all four quorum proofs using only the public fixture bundle."""
    _object(bundle, {"format", "genesis", "proposals", "quorums"}, "round transcript")
    if bundle["format"] != FORMAT:
        raise LedgerError("unknown round transcript format")
    backend = crypto if crypto is not None else OpenSSLCrypto()
    rules = _Rules(bundle["genesis"], bundle["proposals"], backend)
    first, second = rules.proposals
    expected = ((0, "prevote", first), (1, "prevote", second), (2, "prevote", second), (2, "precommit", second))
    if type(bundle["quorums"]) is not list or len(bundle["quorums"]) != len(expected):
        raise LedgerError("unexpected fixture quorum count")
    for proof, identity in zip(bundle["quorums"], expected, strict=True):
        rules.verify(proof)
        if (proof["round"], proof["phase"], proof["proposal"]) != identity:
            raise LedgerError("quorum sequence differs from the qualification scenario")
    return {"passed": True, "verified_quorums": len(expected), "validator_threshold": rules.ledger.quorum,
            "signature_algorithms": list(PQ_ONLY_ALGORITHMS), "chain_id": rules.ledger.chain_id,
            "transcript_sha384_sha3_384": digest("research-round-evidence-v1", bundle)}


def _verify_scope(rules, proof, proposal_body):
    """Check that a valid fixture signature is specific to its signed context."""
    body = rules.body(proof["round"], proof["phase"], proof["proposal"])
    variant = {
        "chain_id": rules.proposals[0], "parent": rules.proposals[0], "height": body["height"] + 1,
        "epoch": body["epoch"] + 1, "roster": rules.proposals[0], "round": body["round"] + 1,
        "phase": "precommit", "proposal": rules.proposals[1],
    }
    validator, signatures = next(iter(proof["signatures"].items()))
    keys = rules.state["validators"][validator]["keys"]
    crypto = rules.ledger.crypto
    for algorithm, signature in signatures.items():
        for field, expected in variant.items():
            other = DOMAIN + canonical({**body, field: expected})
            if crypto.verify(algorithm, keys[algorithm], signature, other):
                raise LedgerError(f"signature unexpectedly authenticates a changed {field}")
        if crypto.verify(algorithm, keys[algorithm], signature, block_message(proposal_body)):
            raise LedgerError("research vote unexpectedly authenticates a native v1 block")
    return tuple(variant)


def _require_refusal(operation, reason):
    try:
        operation()
    except LedgerError as error:
        if str(error) != reason:
            raise
    else:
        raise LedgerError(f"expected signer refusal: {reason}")


def exercise():
    crypto = OpenSSLCrypto()
    genesis, proposals, wallets = _fixture(crypto)
    rules = _Rules(genesis, proposals, crypto)
    first, second = rules.proposals
    with TemporaryDirectory() as temporary, ExitStack() as stack:
        root = Path(temporary)

        def open_signer(identity):
            database = stack.enter_context(closing(sqlite3.connect(
                root / f"{identity}.sqlite3", isolation_level=None
            )))
            return _Signer(database, rules, identity, wallets[identity])

        def reopen(signer):
            signer.database.close()
            return open_signer(signer.validator)

        signers = [open_signer(identity) for identity in wallets]
        first_votes = _quorum(signers[:3], 0, "prevote", first)
        original = signers[0].vote(0, "precommit", first, first_votes)
        signers[0] = reopen(signers[0])
        if signers[0].vote(0, "precommit", first) != original:
            raise LedgerError("the restarted signer did not retain its exact vote")
        _require_refusal(lambda: signers[0].vote(1, "prevote", second),
                         "a prevote quorum for the proposal is required")

        next_votes = _quorum(signers[1:], 1, "prevote", second)
        signers[1].vote(1, "precommit", second, next_votes)
        final_votes = _quorum(signers[:3], 2, "prevote", second, next_votes)
        finality = _quorum(signers[:3], 2, "precommit", second, final_votes)
        signers[0] = reopen(signers[0])
        _require_refusal(lambda: signers[0].vote(1, "prevote", second, next_votes),
                         "round precedes the durable signer position")
        if signers[0].vote(2, "precommit", second) != finality["signatures"][signers[0].validator]:
            raise LedgerError("the second reopen did not retain the exact later-round vote")

    bundle = {"format": FORMAT, "genesis": genesis, "proposals": proposals,
              "quorums": [first_votes, next_votes, final_votes, finality]}
    report = verify_bundle(bundle, crypto)
    report.update({"sqlite_reopen_retained_lock_and_exact_vote": True,
                   "missing_quorum_refused_after_reopen": True,
                   "earlier_round_refused_after_reopen": True,
                   "bound_fields": list(_verify_scope(rules, first_votes, proposals[0])),
                   "v1_finality_domain_rejected": True, "openssl": crypto.version})
    return bundle, report


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    files = parser.add_mutually_exclusive_group()
    files.add_argument("--output", type=Path, help="save the public quorum transcripts")
    files.add_argument("--verify", type=Path, help="replay signatures from a public transcript bundle")
    args = parser.parse_args(argv)
    if args.verify is not None:
        report = verify_bundle(read_json(args.verify))
    else:
        bundle, report = exercise()
        if args.output is not None:
            write_json(args.output, bundle, replace=True)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
