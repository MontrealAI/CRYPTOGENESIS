"""Independently authorized rolling replacement of native mTLS leaves."""

from argparse import ArgumentParser
from dataclasses import dataclass, replace
from hashlib import sha256
import json
from pathlib import Path
from time import time
from types import MappingProxyType

from . import history, history_renewal, wallet
from .codec import canonical, loads
from .crypto import OpenSSLCrypto
from .ledger import PQ_ONLY_ALGORITHMS, _identifier, _integer, _object
from .peer_tls import Topology, _pinned, read_topology
from .research_storage import read_bounded


AUTHORITY = "cryptogenesis.peer-transport-authority.v1"
ROTATION = "cryptogenesis.peer-transport-rotation.v1"
STATE = "cryptogenesis.peer-transport-trust.v1"
DOMAIN = b"CRYPTOGENESIS/independent-peer-transport/v1\x00"
JOURNAL = "transport-renewal.json"
MAX_STEPS = 8
MAX_APPROVAL_SECONDS = 7 * 24 * 3600


def _trusted_bytes(path, expected, label):
    raw = read_bounded(path, 128 * 1024)
    if not _pinned(expected) or sha256(raw).hexdigest() != expected:
        raise ValueError(f"{label} differs from its independent SHA-256 pin")
    return raw


def statement_id(statement):
    return sha256(canonical(statement)).hexdigest()


@dataclass(frozen=True)
class Authority:
    chain_id: str
    topology_pin: str
    identity: str
    ca_pem: str
    signatures: dict
    keyset: frozenset[str]

    def verify(self, bundle, *, authorized_at):
        _object(bundle, {"statement", "approvals"}, "transport rotation bundle")
        self.validate(bundle["statement"], at_unix=authorized_at)
        history.verify_approvals(self.signatures, bundle["approvals"],
                                 DOMAIN + canonical(bundle["statement"]), OpenSSLCrypto())

    def validate(self, statement, *, at_unix):
        _object(statement, {"format", "chain_id", "authority", "revision", "previous", "phase",
                            "peer", "old_pin", "new_pin", "issued_at", "expires_at"}, "transport rotation")
        if (statement["format"], statement["chain_id"], statement["authority"]) != (
            ROTATION, self.chain_id, self.identity,
        ):
            raise ValueError("transport rotation is outside the independently authorized chain and policy")
        _integer(statement["revision"], 1, MAX_STEPS, "transport rotation revision")
        if statement["phase"] not in ("overlap", "retire"):
            raise ValueError("unknown transport rotation phase")
        _identifier(statement["peer"], "transport rotation role")
        for field in ("previous", "old_pin", "new_pin"):
            if not _pinned(statement[field]):
                raise ValueError("transport rotation does not bind exact predecessor and leaves")
        if statement["old_pin"] == statement["new_pin"]:
            raise ValueError("transport rotation must enroll a different leaf")
        issued = _integer(statement["issued_at"], 0, label="transport approval issuance")
        expires = _integer(statement["expires_at"], issued + 1, label="transport approval expiration")
        now = _integer(at_unix, 0, label="transport clock")
        if expires - issued > MAX_APPROVAL_SECONDS or not issued <= now < expires:
            raise ValueError("transport rotation approvals are outside their authorized window")


def read_authority(path, expected, chain_id, topology_pin, ca):
    raw = _trusted_bytes(path, expected, "transport authority")
    config = _object(loads(raw), {"format", "chain_id", "topology_sha256", "ca_sha256", "quorum", "approvers"},
                     "transport authority policy")
    history._commitment(chain_id, "independently trusted genesis commitment")
    if (config["format"], config["chain_id"], config["topology_sha256"]) != (AUTHORITY, chain_id, topology_pin):
        raise ValueError("transport authority does not bind the independently pinned genesis and topology")
    ca_pem = _trusted_bytes(ca, config["ca_sha256"], "transport CA").decode("ascii")
    approvers = _object(config["approvers"], label="transport approvers")
    if len(approvers) not in (4, 7) or type(config["quorum"]) is not int or config["quorum"] != (2 * len(approvers)) // 3 + 1:
        raise ValueError("transport renewal requires an independent three-of-four or five-of-seven quorum")
    distinct = set()
    witnesses = {}
    verifier = OpenSSLCrypto()
    suites = set(PQ_ONLY_ALGORITHMS)
    for name, keys in approvers.items():
        _identifier(name, "transport approval identity")
        _object(keys, suites, "transport approval keyset")
        for algorithm, public in keys.items():
            if type(public) is not str or public in distinct or not verifier.validate_public_key(algorithm, public):
                raise ValueError("transport approval keys must be valid and unique across roles")
            distinct.add(public)
        witnesses[name] = {"threshold": 2, "keys": keys}
    return Authority(chain_id, topology_pin, expected, ca_pem,
                     {"witnesses": witnesses, "witness_threshold": config["quorum"]}, frozenset(distinct))


def approve(authority, name, keys, statement, *, at_unix):
    authority.validate(statement, at_unix=at_unix)
    policy = authority.signatures["witnesses"].get(name)
    if policy is None:
        raise ValueError("unknown independent transport approver")
    eligible = {algorithm: key for algorithm, key in keys.items() if algorithm in policy["keys"]}
    signatures = wallet.sign_message(OpenSSLCrypto(), eligible, DOMAIN + canonical(statement), policy=policy)
    if set(signatures) != set(PQ_ONLY_ALGORITHMS):
        raise ValueError("transport approver requires both independently authorized PQ keys")
    return {"approver": name, "statement": statement_id(statement), "signatures": signatures}


@dataclass(frozen=True)
class View:
    head: str
    revision: int
    topology: Topology
    overlap: dict | None
    used_pins: frozenset[str]


def _view(base, authority, entries, at_unix):
    if type(entries) is not list or len(entries) > MAX_STEPS:
        raise ValueError("transport rotation exceeds the retained journal bound")
    endpoints = dict(base.endpoints)
    used = set(base.allowed_clients())
    head, overlap, previous_time = authority.topology_pin, None, 0
    for revision, entry in enumerate(entries, start=1):
        _object(entry, {"authorized_at", "bundle"}, "retained transport event")
        observed = _integer(entry["authorized_at"], previous_time, at_unix, "retained transport clock")
        bundle = entry["bundle"]
        authority.verify(bundle, authorized_at=observed)
        statement = bundle["statement"]
        if statement["previous"] != head or statement["revision"] != revision:
            raise ValueError("transport rotation does not extend the retained revision")
        peer = statement["peer"]
        endpoint = endpoints.get(peer)
        if endpoint is None or endpoint.pin != statement["old_pin"]:
            raise ValueError("transport renewal cannot change an unenrolled role or its current leaf")
        new_pin = statement["new_pin"]
        if statement["phase"] == "overlap":
            if overlap is not None or new_pin in used:
                raise ValueError("overlap requires a fresh leaf and no already active rotation")
            used.add(new_pin)
            overlap = statement
            endpoints[peer] = replace(endpoint, alternate_pins=(new_pin,))
        else:
            fields = ("peer", "old_pin", "new_pin")
            if overlap is None or any(statement[field] != overlap[field] for field in fields):
                raise ValueError("retirement must complete the exact authorized overlap")
            overlap = None
            endpoints[peer] = replace(endpoint, pin=new_pin, alternate_pins=())
        head, previous_time = statement_id(statement), observed
    return View(head, len(entries), Topology(MappingProxyType(endpoints), base.observer_pins),
                overlap, frozenset(used))


def _entries(stored, authority):
    _object(stored, {"format", "authority", "chain_id", "entries"}, "retained transport journal")
    if (stored["format"], stored["authority"], stored["chain_id"]) != (STATE, authority.identity, authority.chain_id):
        raise ValueError("retained transport journal uses another independently pinned policy or chain")
    return stored["entries"]


def _read(state, authority):
    path = state / JOURNAL
    if not path.exists() and not path.is_symlink():
        return []
    return _entries(history_renewal._load_private(path), authority)


def _require_head(view, expected_head):
    if not _pinned(expected_head) or view.head != expected_head:
        raise ValueError("retained transport revision differs from the independently required head")


def resolve(state, base, authority, expected_head, *, at_unix):
    """Require the exact independently retained head even after a full local restore."""
    with history_renewal._state_lock(state) as directory:
        view = _view(base, authority, _read(directory, authority), at_unix)
        _require_head(view, expected_head)
    return view


def install(state, base, authority, bundle, *, current_head, next_head, at_unix):
    """Publish an authenticated next event or leave the complete journal intact."""
    with history_renewal._state_lock(state) as directory:
        entries = _read(directory, authority)
        current = _view(base, authority, entries, at_unix)
        _require_head(current, current_head)
        advanced = [*entries, {"authorized_at": at_unix, "bundle": bundle}]
        view = _view(base, authority, advanced, at_unix)
        _require_head(view, next_head)
        wallet.write_json(directory / JOURNAL, {
            "format": STATE, "authority": authority.identity, "chain_id": authority.chain_id, "entries": advanced,
        }, replace=True)
    return view


def operator_topology(base, state, *, chain_id, topology_pin, ca, authority_file=None,
                      authority_pin=None, expected_head=None, at_unix):
    if authority_file is None and authority_pin is None and expected_head is None:
        journal = state / JOURNAL
        if journal.exists() or journal.is_symlink():
            raise ValueError("this operator must supply its independent transport renewal policy and head")
        return base, None
    if authority_file is None or authority_pin is None or expected_head is None:
        raise ValueError("transport renewal requires its authority file, authority pin and retained head")
    authority = read_authority(authority_file, authority_pin, chain_id, topology_pin, ca)
    return resolve(state, base, authority, expected_head, at_unix=at_unix).topology, authority


def create_statement(view, authority, peer, new_pin, *, phase, at_unix, expires_at):
    endpoint = view.topology.endpoints.get(peer)
    if endpoint is None:
        raise ValueError("unknown configured peer for transport renewal")
    if phase == "overlap" and (view.overlap is not None or new_pin in view.used_pins):
        raise ValueError("overlap requires a fresh leaf and no already active rotation")
    if phase == "retire" and (view.overlap is None or view.overlap["peer"] != peer
                              or view.overlap["new_pin"] != new_pin):
        raise ValueError("retirement must complete the exact authorized overlap")
    statement = {"format": ROTATION, "chain_id": authority.chain_id, "authority": authority.identity,
                 "revision": view.revision + 1, "previous": view.head, "phase": phase, "peer": peer,
                 "old_pin": endpoint.pin, "new_pin": new_pin, "issued_at": at_unix, "expires_at": expires_at}
    authority.validate(statement, at_unix=at_unix)
    return statement


def assemble(authority, statement, fragments, *, at_unix):
    approvals = {}
    commitment = statement_id(statement)
    for fragment in fragments:
        _object(fragment, {"approver", "statement", "signatures"}, "transport approval fragment")
        name = _identifier(fragment["approver"], "transport approval identity")
        if name in approvals or fragment["statement"] != commitment:
            raise ValueError("duplicate approver or a transport approval for a different statement")
        approvals[name] = fragment["signatures"]
    bundle = {"statement": statement, "approvals": approvals}
    authority.verify(bundle, authorized_at=at_unix)
    return bundle


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--authority", required=True, type=Path)
    parser.add_argument("--authority-pin", required=True)
    parser.add_argument("--chain-id", required=True)
    parser.add_argument("--topology", required=True, type=Path)
    parser.add_argument("--topology-pin", required=True)
    parser.add_argument("--ca", required=True, type=Path)
    commands = parser.add_subparsers(dest="command", required=True)
    propose = commands.add_parser("propose", help="prepare a publicly reviewable rotation statement")
    propose.add_argument("--state", type=Path, required=True)
    propose.add_argument("--current-head", required=True)
    propose.add_argument("--peer", required=True)
    propose.add_argument("--leaf", type=Path, required=True)
    propose.add_argument("--phase", choices=("overlap", "retire"), required=True)
    propose.add_argument("--valid-for", type=int, default=24 * 3600)
    propose.add_argument("--output", type=Path, required=True)
    authorize = commands.add_parser("approve", help="use one separate offline dual-PQ approval wallet")
    authorize.add_argument("--statement", required=True, type=Path)
    authorize.add_argument("--name", required=True)
    authorize.add_argument("--wallet", required=True, type=Path)
    authorize.add_argument("--output", required=True, type=Path)
    bundle = commands.add_parser("assemble", help="verify distinct approvals and create the next deployment bundle")
    bundle.add_argument("--statement", required=True, type=Path)
    bundle.add_argument("--approval", action="append", required=True, type=Path)
    bundle.add_argument("--output", required=True, type=Path)
    apply = commands.add_parser("install", help="advance the local revision by one exact step")
    apply.add_argument("--state", type=Path, required=True)
    apply.add_argument("--current-head", required=True)
    apply.add_argument("--next-head", required=True)
    apply.add_argument("--bundle", type=Path, required=True)
    inspect = commands.add_parser("verify", help="replay the public authorization journal under an independent head pin")
    inspect.add_argument("--journal", type=Path, required=True)
    inspect.add_argument("--head", required=True)
    args = parser.parse_args(argv)
    now = int(time())
    try:
        base = read_topology(args.topology, args.topology_pin, args.chain_id)
        authority = read_authority(args.authority, args.authority_pin, args.chain_id, args.topology_pin, args.ca)
        if args.command == "propose":
            from .peer_tls import certificate_pin

            current = resolve(args.state, base, authority, args.current_head, at_unix=now)
            statement = create_statement(current, authority, args.peer, certificate_pin(args.leaf),
                                         phase=args.phase, at_unix=now, expires_at=now + args.valid_for)
            wallet.write_json(args.output, statement)
            print(statement_id(statement))
        elif args.command == "approve":
            keys = wallet.load_wallet(args.wallet, OpenSSLCrypto())
            wallet.write_json(args.output, approve(authority, args.name, keys, wallet.read_json(args.statement),
                                                   at_unix=now))
        elif args.command == "assemble":
            if len(args.approval) > len(authority.signatures["witnesses"]):
                raise ValueError("too many transport approval fragments")
            result = assemble(authority, wallet.read_json(args.statement), [wallet.read_json(p) for p in args.approval],
                              at_unix=now)
            wallet.write_json(args.output, result)
        elif args.command == "install":
            result = install(args.state, base, authority, wallet.read_json(args.bundle),
                             current_head=args.current_head, next_head=args.next_head, at_unix=now)
            print(json.dumps({"head": result.head, "revision": result.revision,
                              "phase": "overlap" if result.overlap else "stable"}, sort_keys=True))
        else:
            view = _view(base, authority, _entries(wallet.read_json(args.journal), authority), now)
            _require_head(view, args.head)
            print(json.dumps({"head": view.head, "revision": view.revision, "verified": True,
                              "phase": "overlap" if view.overlap else "stable",
                              "peers": {name: endpoint.pins() for name, endpoint in view.topology.endpoints.items()}},
                             sort_keys=True))
    except (ValueError, OSError) as error:
        parser.exit(1, f"transport renewal: {error}\n")


if __name__ == "__main__":
    main()
