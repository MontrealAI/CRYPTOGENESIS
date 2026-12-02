"""Verify an exact external review dossier without activating consensus or custody."""

from hashlib import sha384, sha3_384
from hmac import compare_digest
from pathlib import Path
import re
from stat import S_ISREG

from cryptogenesis.codec import canonical, digest
from cryptogenesis.history import _check_no_role_overlap
from cryptogenesis.ledger import LedgerError, _identifier, _integer, _object
from cryptogenesis.wallet_storage import regular_fd
from os import fdopen, fstat

DOMAIN = b"SOVEREIGN/production-admission-dossier/v1\x00"
SCHEMA = "sovereign.production-admission-dossier.v1"
POLICY = "sovereign.external-admission-reviewers.v1"
REVISION = re.compile("[0-9a-f]{40}")
TOPOLOGY = re.compile("[0-9a-f]{64}")
DIGEST = re.compile("[0-9a-f]{96}:[0-9a-f]{96}")
FILES = {
    "execution": frozenset({"runtime", "metering", "isolation", "determinism", "performance", "economics", "recovery"}),
    "commerce": frozenset({"rights", "conservation", "disputes", "metering", "performance", "recovery"}),
    "pq-family": frozenset({"provider", "interoperability", "independent-cryptanalysis", "devices", "migration", "recovery"}),
}
ROLES = {
    "execution": frozenset({"protocol", "runtime", "operations", "economics"}),
    "commerce": frozenset({"application-security", "rights", "settlement", "operations"}),
    "pq-family": frozenset({"cryptography", "provider", "custody", "governance"}),
}


def reviewer_pin(policy):
    return digest("sovereign-external-admission-policy-v1", policy)


def signing_message(statement):
    return DOMAIN + canonical(statement)


def artifact_commitment(path):
    left, right = sha384(), sha3_384()
    with fdopen(regular_fd(Path(path)), "rb") as file:
        info = fstat(file.fileno())
        if not S_ISREG(info.st_mode) or info.st_size == 0:
            raise LedgerError("review evidence requires a nonempty regular file")
        size = 0
        for data in iter(lambda: file.read(64 * 1024), b""):
            size += len(data)
            if size > info.st_size:
                raise LedgerError("review evidence changed while reading")
            left.update(data)
            right.update(data)
        if size != info.st_size:
            raise LedgerError("review evidence changed while reading")
    return left.hexdigest() + ":" + right.hexdigest()


def verify(ledger, policy, pin, packet, files, *, release, deployment, now, protected_keys=()):
    """Check package bytes, independent role signatures and exact deployment scope."""
    _object(policy, {"schema", "scope", "reviewers"}, "admission review policy")
    _object(packet, {"statement", "signatures"}, "admission dossier")
    statement = _object(packet["statement"], {"schema", "scope", "component", "chain", "release", "deployment",
                                             "issued_at", "valid_until", "evidence"}, "admission statement")
    scope = _identifier(statement["scope"], "review scope")
    if scope not in FILES or policy["schema"] != POLICY or policy["scope"] != scope:
        raise LedgerError("the admission reviewers are enrolled for another scope")
    if type(pin) is not str or not DIGEST.fullmatch(pin) or not compare_digest(reviewer_pin(policy), pin):
        raise LedgerError("independently approved reviewer policy does not match")
    if (type(release) is not str or not REVISION.fullmatch(release) or type(deployment) is not str
            or not DIGEST.fullmatch(deployment) or statement["schema"] != SCHEMA or statement["chain"] != ledger.chain_id
            or statement["release"] != release or statement["deployment"] != deployment):
        raise LedgerError("review dossier differs from the exact proposed source and deployment")
    _identifier(statement["component"], "reviewed component")
    issued = _integer(statement["issued_at"], label="review issuance")
    expires = _integer(statement["valid_until"], issued + 1, label="review expiration")
    if not issued <= _integer(now, label="verification time") < expires:
        raise LedgerError("review endorsement is stale")
    state = ledger.state
    reviewers = _object(policy["reviewers"], set(ROLES[scope]), "independent review roles")
    signatures = _object(packet["signatures"], set(ROLES[scope]), "independent reviewer signatures")
    keys = set(protected_keys)
    for role, entry in reviewers.items():
        ledger._policy(entry, state["retired_families"], admitted=ledger.active_algorithms)
        public = set(entry["keys"].values())
        if keys & public:
            raise LedgerError("admission review roles must have disjoint keys")
        keys.update(public)
        ledger._authorize(entry, signatures[role], signing_message(statement), state["retired_families"], exclude_retired=True)
    _check_no_role_overlap(state, keys - set(protected_keys))
    supplied = _object(files, set(FILES[scope]), "review evidence files")
    commitments = _object(statement["evidence"], set(FILES[scope]), "review evidence commitments")
    for label, file in supplied.items():
        if artifact_commitment(file) != commitments[label]:
            raise LedgerError(f"review evidence differs from its signed commitment for {label}")
    return {"scope": scope, "component": statement["component"], "release": release, "deployment": deployment,
            "evidence": digest("sovereign-external-admission-dossier-v1", statement),
            "financial_authority": "none", "status": "exact-signed-evidence-verified"}
