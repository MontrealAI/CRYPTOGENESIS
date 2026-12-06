"""Check typed missions with exact arithmetic or a locally measured artifact."""

from hashlib import sha256
import os
import re
import stat

from cryptogenesis.codec import MAX_BYTES, canonical, digest, loads
from cryptogenesis.wallet_storage import regular_fd


VERSION = 1
MAX_ENTRIES = 256
MAX_ARTIFACT_BYTES = 64 * 1024 * 1024
ID = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,95}\Z")
AMOUNT = re.compile(r"(?:0|[1-9][0-9]{0,77})\Z")
SHA256 = re.compile(r"[0-9a-f]{64}\Z")


class ContractError(ValueError):
    """The document lies outside the typed validation contract."""


def fields(value, expected):
    if type(value) is not dict or value.keys() != expected:
        raise ContractError("unexpected fields")


def identifier(value):
    if type(value) is not str or not ID.fullmatch(value):
        raise ContractError("invalid identifier")
    return value


def amount(value):
    if type(value) is not str or not AMOUNT.fullmatch(value):
        raise ContractError("use an exact nonnegative amount with at most 78 decimal digits")
    return int(value)


def mission_id(mission):
    fields(mission, {"version", "id", "purpose", "claim"})
    if type(mission["version"]) is not int or mission["version"] != VERSION:
        raise ContractError("unsupported contract version")
    identifier(mission["id"])
    purpose = mission["purpose"]
    if (type(purpose) is not str or not purpose.isascii() or not purpose.strip() or len(purpose) > 240
            or any(ord(c) < 32 or ord(c) > 126 for c in purpose)):
        raise ContractError("supply a printable purpose of 1 to 240 characters")
    claim = mission["claim"]
    if type(claim) is not dict or type(claim.get("kind")) is not str:
        raise ContractError("a typed claim is required")
    return digest("validation-intelligence-mission-v1", mission)


def receipt(identity, method, status, reason, observation, evidence):
    result = {"version": VERSION, "mission": identity, "method": method,
              "status": status, "reason": reason, "observation": observation,
              "evidence": None if evidence is None else digest("validation-intelligence-evidence-v1", evidence),
              "authority": "verification-only"}
    return {**result, "receipt": digest("validation-intelligence-receipt-v1", result)}


def escrow_observation(evidence):
    """Sum a bounded list of declared economic effects, with one entry per ID."""
    fields(evidence, {"effects", "outstanding"})
    outstanding = amount(evidence["outstanding"])
    effects = evidence["effects"]
    if type(effects) is not list or len(effects) > MAX_ENTRIES:
        raise ContractError("invalid effect count")
    counts = {"payment": 0, "refund": 0}
    seen = set()
    duplicate = None
    for effect in effects:
        fields(effect, {"id", "kind", "amount"})
        key = identifier(effect["id"])
        kind = effect["kind"]
        value = amount(effect["amount"])
        if kind not in ("payment", "refund") or value <= 0:
            raise ContractError("invalid payment or refund")
        if key in seen:
            duplicate = key
            continue
        seen.add(key)
        counts[kind] += value
    return {**{kind: str(value) for kind, value in counts.items()}, "outstanding": str(outstanding),
            "accounted": str(sum(counts.values()) + outstanding), "distinct_effects": len(seen),
            "duplicate": duplicate}


def _escrow(claim, identity, evidence):
    method = "exact-escrow-v1"
    fields(claim, {"kind", "funded", "phase"})
    funded = amount(claim["funded"])
    if funded <= 0 or claim["phase"] not in ("open", "closed"):
        raise ContractError("invalid funded escrow requirement")
    try:
        observed = escrow_observation(evidence)
    except ContractError:
        return receipt(identity, method, "FAIL", "MALFORMED_EVIDENCE", None, evidence)
    if observed["duplicate"] is not None:
        reason = "DUPLICATE_EFFECT"
    elif int(observed["accounted"]) != funded:
        reason = "ESCROW_MISMATCH"
    elif (observed["outstanding"] == "0") != (claim["phase"] == "closed"):
        reason = "PHASE_MISMATCH"
    else:
        return receipt(identity, method, "PASS", "ESCROW_RECONCILED", observed, evidence)
    return receipt(identity, method, "FAIL", reason, observed, evidence)


def _artifact(claim, identity, evidence):
    method = "local-sha256-v1"
    fields(claim, {"kind", "bytes", "sha256"})
    if (type(claim["bytes"]) is not int or not 0 <= claim["bytes"] <= MAX_ARTIFACT_BYTES
            or type(claim["sha256"]) is not str or not SHA256.fullmatch(claim["sha256"])):
        raise ContractError("invalid expected artifact digest or size")
    fields(evidence, {"bytes", "sha256"})
    if (type(evidence["bytes"]) is not int or not 0 <= evidence["bytes"] <= MAX_ARTIFACT_BYTES
            or type(evidence["sha256"]) is not str or not SHA256.fullmatch(evidence["sha256"])):
        raise ContractError("invalid observed artifact digest or size")
    matches = all(claim[key] == evidence[key] for key in ("bytes", "sha256"))
    return receipt(identity, method, "PASS" if matches else "FAIL",
                   "ARTIFACT_MATCH" if matches else "ARTIFACT_MISMATCH", evidence, evidence)


def evaluate(mission, evidence=None):
    """Route typed inputs without executing candidate-supplied code or commands."""
    identity = mission_id(mission)
    claim = mission["claim"]
    checker = {"escrow-reconciliation": _escrow, "artifact-sha256": _artifact}.get(claim["kind"])
    if checker is None:
        return receipt(identity, "unavailable", "ABSTAIN", "UNSUPPORTED_CLAIM", None, None)
    if evidence is None:
        return receipt(identity, "unavailable", "ABSTAIN", "MISSING_EVIDENCE", None, None)
    return checker(claim, identity, evidence)


def _regular(path):
    source = os.fdopen(regular_fd(path), "rb")
    if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
        source.close()
        raise ContractError("input must be a regular file")
    return source


def read_document(path, limit=MAX_BYTES):
    with _regular(path) as source:
        document = source.read(limit + 1)
    if len(document) > limit:
        raise ContractError("document exceeds its admitted byte budget")
    return loads(document)


def measure_artifact(path):
    """Measure a bounded file selected by the caller, never by its contents."""
    fingerprint = sha256()
    size = 0
    with _regular(path) as source:
        while chunk := source.read(64 * 1024):
            size += len(chunk)
            if size > MAX_ARTIFACT_BYTES:
                raise ContractError("artifact exceeds 64 MiB")
            fingerprint.update(chunk)
    return {"bytes": size, "sha256": fingerprint.hexdigest()}


def render(result):
    return canonical(result).decode("ascii")
