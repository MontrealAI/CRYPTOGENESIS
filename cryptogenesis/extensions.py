"""Versioned evidence interchange with explicit authority isolation."""

from argparse import ArgumentParser
from hashlib import sha256
from hmac import compare_digest
import os
from pathlib import Path
import re
import sqlite3
from time import time

from . import history, wallet
from .codec import canonical, digest, loads
from .ledger import _identifier, _integer, _object


REGISTRY = "cryptogenesis.extension-registry.v1"
RECORD = "cryptogenesis.extension-evidence.v1"
DOMAIN = b"CRYPTOGENESIS/extension-evidence/v1\x00"
ARTIFACT_LIMIT = 64 * 1024 * 1024
CAPABILITIES = frozenset({"research-evidence", "contribution-review", "job-docket",
                          "capability-receipt", "opportunity-brief", "application-evidence"})
KNOWN_LANES = {"autogenesis": "research-evidence", "proof-of-contribution": "contribution-review",
               "agi-jobs": "job-docket", "living-capability-graph": "capability-receipt",
               "frontier": "opportunity-brief"}
VERSION_TWO_LANES = {"agi-fleet": "fleet-execution-receipt", "successor": "successor-qualification",
                     "alpha-genesis-flywheel": "retained-capability-evidence"}
_HEX = re.compile(r"[0-9a-f]{64}")


def registry_pin(registry):
    return digest("external-extension-registry", registry)


def message(body):
    return DOMAIN + canonical(body)


def validate_registry(ledger, registry, pin, *, protected_keys=()):
    _object(registry, {"schema", "chain_id", "version", "extensions"}, "extension registry")
    if registry["schema"] != REGISTRY or registry["chain_id"] != ledger.chain_id:
        raise ValueError("extension registry belongs to another chain or interface")
    history._commitment(pin, "independently approved registry digest")
    if not compare_digest(registry_pin(registry), pin):
        raise ValueError("extension registry differs from the approved digest")
    _integer(registry["version"], 1, label="extension registry version")
    accepted_kinds, known_lanes = CAPABILITIES, KNOWN_LANES
    if registry["version"] >= 2:
        accepted_kinds = CAPABILITIES | frozenset(VERSION_TWO_LANES.values())
        known_lanes = {**KNOWN_LANES, **VERSION_TWO_LANES}
    roles = _object(registry["extensions"], label="extension principals")
    if not 1 <= len(roles) <= 64:
        raise ValueError("registry must contain between one and 64 extension principals")
    state = ledger.state
    used = set(protected_keys)
    enrolled = set()
    for name, entry in roles.items():
        _identifier(name, "extension identity")
        _object(entry, {"capabilities", "policy"}, "extension authorization")
        capabilities = entry["capabilities"]
        if (type(capabilities) is not list or not capabilities or
                any(type(kind) is not str or kind not in accepted_kinds for kind in capabilities)
                or len(set(capabilities)) != len(capabilities)):
            raise ValueError("extensions grant evidence scopes only")
        if name in known_lanes and set(capabilities) != {known_lanes[name]}:
            raise ValueError("the integration lane has one fixed evidence capability")
        ledger._policy(entry["policy"], state["retired_families"], admitted=ledger.active_algorithms)
        for public in entry["policy"]["keys"].values():
            if public in used:
                raise ValueError("extension signing keys must be distinct and unprivileged")
            used.add(public)
            enrolled.add(public)
        ledger._ensure_distinct_keys(state, entry["policy"])
    history._check_no_role_overlap(state, enrolled)
    return roles


def verify(ledger, registry, pin, record, *, at_unix=None, protected_keys=()):
    roles = validate_registry(ledger, registry, pin, protected_keys=protected_keys)
    _object(record, {"body", "signatures"}, "signed extension evidence")
    body = _object(record["body"], {"schema", "chain_id", "height", "tip", "registry",
                                    "principal", "capability", "sequence", "issued_at",
                                    "expires_at", "artifact"}, "extension evidence body")
    principal = _identifier(body["principal"], "extension principal")
    if (body["schema"] != RECORD or principal not in roles or body["registry"] != pin
            or body["chain_id"] != ledger.chain_id or type(body["height"]) is not int
            or body["height"] != ledger.height or body["tip"] != ledger.tip):
        raise ValueError("extension evidence must bind the currently certified chain and registry")
    if body["capability"] not in roles[principal]["capabilities"]:
        raise ValueError("extension capability is outside its approved scope")
    _integer(body["sequence"], 1, label="extension evidence sequence")
    issued = _integer(body["issued_at"], label="extension evidence issuance")
    expires = _integer(body["expires_at"], issued + 1, label="extension evidence expiration")
    now = int(time()) if at_unix is None else _integer(at_unix, label="extension verification time")
    if not issued <= now < expires or expires - issued > 86_400:
        raise ValueError("extension evidence is stale or outside the allowed lifetime")
    artifact = _object(body["artifact"], {"sha256", "size", "format"}, "content-addressed evidence")
    if type(artifact["sha256"]) is not str or not _HEX.fullmatch(artifact["sha256"]):
        raise ValueError("extension evidence requires a SHA-256 commitment")
    _integer(artifact["size"], 1, ARTIFACT_LIMIT, "extension artifact size")
    if artifact["format"] not in ("application/json", "application/pdf", "application/zip", "text/plain"):
        raise ValueError("unsupported passive evidence format")
    ledger._authorize(roles[principal]["policy"], record["signatures"], message(body),
                      ledger.state["retired_families"], exclude_retired=True)
    return {"schema": "cryptogenesis.extension-receipt.v1", "id": digest("extension-evidence", body),
            "principal": principal, "capability": body["capability"], "height": body["height"],
            "status": "evidence-only", "artifact_sha256": artifact["sha256"]}


def verify_artifact(body, path):
    expected = body["artifact"]
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    with os.fdopen(os.open(path, flags), "rb") as stream:
        from stat import S_ISREG
        info = os.fstat(stream.fileno())
        if not S_ISREG(info.st_mode) or info.st_size != expected["size"]:
            raise ValueError("evidence file differs from its committed size")
        result, size = sha256(), 0
        for chunk in iter(lambda: stream.read(64 * 1024), b""):
            size += len(chunk)
            if size > expected["size"]:
                raise ValueError("evidence file exceeds its committed size")
            result.update(chunk)
    if size != expected["size"] or result.hexdigest() != expected["sha256"]:
        raise ValueError("evidence file differs from its committed digest")


class Inbox:
    """Persistent evidence intake. It has no transaction or native signing methods."""

    def __init__(self, directory, chain_id, pin):
        root = Path(directory)
        root.mkdir(parents=True, mode=0o700, exist_ok=True)
        info = root.stat()
        if root.is_symlink() or info.st_uid != os.geteuid() or info.st_mode & 0o077:
            raise ValueError("extension inbox requires a private operator-owned directory")
        path = root / "extensions.sqlite3"
        if path.is_symlink():
            raise ValueError("extension inbox database cannot be a symbolic link")
        self.db = sqlite3.connect(path, isolation_level=None)
        self.chain_id, self.pin = chain_id, pin
        try:
            self.db.execute("PRAGMA synchronous=FULL")
            self.db.executescript("""
                CREATE TABLE IF NOT EXISTS identity (slot INTEGER PRIMARY KEY, binding BLOB NOT NULL);
                CREATE TABLE IF NOT EXISTS evidence (
                    principal TEXT, sequence INTEGER, id TEXT NOT NULL UNIQUE, record BLOB NOT NULL, receipt BLOB NOT NULL,
                    PRIMARY KEY (principal,sequence)
                );
            """)
            binding = canonical({"chain_id": chain_id, "registry": pin})
            self.db.execute("INSERT OR IGNORE INTO identity VALUES (0,?)", (binding,))
            if self.db.execute("SELECT binding FROM identity").fetchone()[0] != binding:
                raise ValueError("extension inbox requires its original chain and registry pins")
        except BaseException:
            self.db.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.db.close()

    def accept(self, ledger, registry, record, artifact_path, *, at_unix=None, protected_keys=()):
        if ledger.chain_id != self.chain_id:
            raise ValueError("extension inbox belongs to another genesis")
        receipt = verify(ledger, registry, self.pin, record, at_unix=at_unix, protected_keys=protected_keys)
        verify_artifact(record["body"], artifact_path)
        body = record["body"]
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            query = self.db.execute("SELECT id,receipt FROM evidence WHERE principal=? AND sequence=?",
                                    (body["principal"], body["sequence"])).fetchone()
            if query:
                if query[0] != receipt["id"]:
                    raise ValueError("a different statement already holds this extension sequence")
                return loads(query[1])
            last = self.db.execute("SELECT max(sequence) FROM evidence WHERE principal=?",
                                   (body["principal"],)).fetchone()[0]
            if body["sequence"] <= (last or 0):
                raise ValueError("extension evidence sequence rolls back its principal")
            self.db.execute("INSERT INTO evidence VALUES (?,?,?,?,?)", (body["principal"], body["sequence"],
                            receipt["id"], canonical(record), canonical(receipt)))
        return receipt

    def entries(self, *, limit=25):
        _integer(limit, 1, 64, "extension result limit")
        return [loads(receipt) for (receipt,) in self.db.execute("SELECT receipt FROM evidence ORDER BY rowid DESC LIMIT ?",
                                                               (limit,))]


def main(argv=None):
    from .wallet_app import WalletHistory
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--genesis", type=Path, required=True)
    parser.add_argument("--chain-id", required=True)
    parser.add_argument("--seals", type=Path, required=True)
    parser.add_argument("--trust-state", type=Path, required=True)
    parser.add_argument("--registry", type=Path, required=True)
    parser.add_argument("--registry-pin", required=True)
    parser.add_argument("--inbox", type=Path, required=True)
    parser.add_argument("--record", type=Path)
    parser.add_argument("--artifact", type=Path)
    args = parser.parse_args(argv)
    try:
        ledger = WalletHistory(wallet.read_json(args.genesis), args.seals, args.trust_state, args.chain_id).ledger()
        registry = wallet.read_json(args.registry)
        validate_registry(ledger, registry, args.registry_pin)
        if bool(args.record) != bool(args.artifact):
            parser.error("supply the signed record and exact passive artifact together")
        with Inbox(args.inbox, args.chain_id, args.registry_pin) as box:
            result = box.accept(ledger, registry, wallet.read_json(args.record), args.artifact) if args.record else box.entries()
        print(canonical(result).decode())
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error) as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    main()
