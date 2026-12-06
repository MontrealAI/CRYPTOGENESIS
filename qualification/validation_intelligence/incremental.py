"""Verify exact claims across a certified TEST suffix, with optional witnessed bootstrap."""

from pathlib import Path
import time

from cryptogenesis import history
from cryptogenesis.codec import MAX_INT, digest
from cryptogenesis.custody import _commitment
from cryptogenesis.ledger import LedgerError
from cryptogenesis.wallet import WalletError

from .. import checkpoint_sync, native_history
from ..tokenogenesis.native_demo import KeylessCrypto
from ..unified_rules import StandardNativeLedger
from .engine import ContractError, fields, read_document, receipt
from .native import MAX_BATCH, MAX_HEIGHT, METHOD, PIN_FIELDS, _admitted_genesis, _observations, _observed_receipt, _policy


TRUST = "validation-checkpoint-trust-v1"
SEQUENCE = "validation-checkpoint-sequence-v1"
MAX_SUFFIX = MAX_HEIGHT


class WitnessOutsideValidity(ContractError):
    """An authenticated starting checkpoint is outside its acceptance time."""


def _plan(missions):
    if type(missions) is not list or not 1 <= len(missions) <= MAX_BATCH:
        raise ContractError("incremental verification requires 1 to 64 native contracts")
    prepared = [_policy(mission, maximum_height=MAX_INT) for mission in missions]
    groups = {}
    chain_id = prepared[0][0]["chain_id"]
    for index, (claim, identity) in enumerate(prepared):
        if claim["chain_id"] != chain_id:
            raise ContractError("one incremental request may use only one chain")
        group = groups.setdefault(claim["height"], [])
        if group and any(claim[key] != group[0][1][key] for key in PIN_FIELDS):
            raise ContractError("claims at a height must use the same exact checkpoint")
        group.append((index, claim, identity))
    return chain_id, sorted(groups.items())


def _trusted_checkpoint(trust, chain_id):
    fields(trust, {"schema", "policy", "policy_pin", "head"})
    if trust["schema"] != TRUST:
        raise ContractError("unsupported validation checkpoint trust contract")
    _commitment(trust["policy_pin"], "independent witness policy")
    head = trust["head"]
    fields(head, checkpoint_sync.HEAD_FIELDS)
    if head["chain_id"] != chain_id or type(head["height"]) is not int or not 1 <= head["height"] <= MAX_INT:
        raise ContractError("independently trusted anchor has the wrong chain or height")
    for name in ("block_id", "state_root"):
        _commitment(head[name], name)
    return head


def _verification_time(as_of):
    now = int(time.time())
    if as_of is not None and (type(as_of) is not int or not 0 <= as_of <= now):
        raise ContractError("historical witness verification requires a past or current Unix time")
    return now if as_of is None else as_of


def _restore(genesis, chain_id, base, trust, head, at_unix):
    bundle = read_document(base / "checkpoint.json")
    backend = KeylessCrypto()
    statement = bundle.get("statement") if type(bundle) is dict else None
    if type(statement) is dict:
        issued, expires = statement.get("issued_at"), statement.get("valid_until")
        if type(issued) is int and type(expires) is int and not issued <= at_unix < expires:
            # Authenticate the stale statement without allowing its pages to establish a live view.
            anchor, _ = history.authenticate(trust["policy"], trust["policy_pin"], bundle, at_unix=issued,
                                             minimum_height=head["height"], backend=backend)
            if {field: anchor[field] for field in checkpoint_sync.HEAD_FIELDS} != head:
                raise LedgerError("outdated witness names a different independently retained head")
            raise WitnessOutsideValidity("checkpoint is outside its signed validity window")
    manifest = read_document(base / "snapshot" / "manifest.json")

    def fetch(commitment):
        return read_document(base / "snapshot" / "pages" / checkpoint_sync.page_name(commitment))

    ledger, keys = checkpoint_sync.restore_ledger(
        genesis, chain_id, trust["policy"], trust["policy_pin"], bundle, manifest, fetch,
        at_unix=at_unix, minimum_height=head["height"], backend=backend,
    )
    if checkpoint_sync.state_head(ledger) != head:
        raise LedgerError("witnessed snapshot differs from the independently retained head")
    statement = bundle["statement"]
    return ledger, keys, digest("validation-witness-statement-v1", statement), statement


def _disposition(error, *, anchor=False):
    cause = error.__cause__
    if isinstance(error, OSError) or (isinstance(error, WalletError) and isinstance(cause, OSError)):
        return "ABSTAIN", "NATIVE_EVIDENCE_UNAVAILABLE"
    if isinstance(cause, ImportError):
        return "ABSTAIN", "NATIVE_RUNTIME_UNAVAILABLE"
    if anchor and isinstance(error, WitnessOutsideValidity):
        return "ABSTAIN", "WITNESS_OUTSIDE_VALIDITY"
    return "FAIL", "WITNESSED_CHECKPOINT_REJECTED" if anchor else "NATIVE_REPLAY_REJECTED"


def verify_successors(missions, archive, *, checkpoint=None, trust=None, as_of=None):
    """Check bounded exact pins in height order and return receipts in input order.

    The trusted head and witness policy come from the verifier. Every successor
    is checked under the existing native finality and witness-role rules.
    """
    chain_id, groups = _plan(missions)
    if (checkpoint is None) != (trust is None) or (as_of is not None and checkpoint is None):
        raise ContractError("a portable checkpoint and independent trust contract must be supplied together")
    archive = Path(archive)
    head = _trusted_checkpoint(trust, chain_id) if trust is not None else None
    floor = head["height"] if head is not None else 0
    if groups[0][0] < floor or groups[-1][0] - floor > MAX_SUFFIX:
        raise ContractError("requested claims are outside the witnessed base and bounded suffix")
    context = {
        "schema": SEQUENCE, "chain_id": chain_id, "mode": "certificates-from-genesis",
        "authority": "verification-only", "anchor": None, "verified_seals": 0,
    }
    at_unix = None
    if head is not None:
        at_unix = _verification_time(as_of)
        context["mode"] = "current-witness" if as_of is None else "historical-witness"
        context["anchor"] = {"head": head, "policy": trust["policy_pin"], "checked_at": at_unix,
                             "statement": None, "issued_at": None, "valid_until": None}
    results = [None] * len(missions)

    def reject(rows, status, reason):
        for index, _, identity in rows:
            results[index] = receipt(identity, METHOD, status, reason, None, None)

    def reject_all(status, reason):
        for _, rows in groups:
            reject(rows, status, reason)
        return {**context, "receipts": results}

    try:
        genesis = read_document(archive / "genesis.json")
        if not _admitted_genesis(genesis):
            return reject_all("ABSTAIN", "UNSUPPORTED_NATIVE_PROFILE")
        if head is None:
            ledger, keys = StandardNativeLedger(genesis, KeylessCrypto()), ()
            if ledger.chain_id != chain_id:
                raise LedgerError("native genesis differs from the independent chain pin")
        else:
            ledger, keys, statement_pin, statement = _restore(genesis, chain_id, Path(checkpoint), trust, head, at_unix)
            context["anchor"].update(statement=statement_pin, issued_at=statement["issued_at"],
                                     valid_until=statement["valid_until"])
    except (OSError, ValueError, KeyError, TypeError) as error:
        return reject_all(*_disposition(error, anchor=head is not None))

    read_seal = native_history.seal_reader(archive / "seals")
    abandoned = False
    for height, rows in groups:
        if abandoned:
            reject(rows, "ABSTAIN", "PREDECESSOR_UNVERIFIED")
            continue
        try:
            while ledger.height < height:
                ledger = native_history.verify_certified(ledger, read_seal(ledger.height + 1), witness_keys=keys)
                context["verified_seals"] += 1
            claims = [claim for _, claim, _ in rows]
            if ledger.tip != claims[0]["tip"]:
                raise LedgerError("certified history differs from the independent tip")
            observations = _observations(ledger, claims)
        except (OSError, ValueError, KeyError, TypeError) as error:
            reject(rows, *_disposition(error))
            abandoned = True
            continue
        for (index, _, identity), (reason, observed) in zip(rows, observations, strict=True):
            results[index] = _observed_receipt(identity, reason, observed)
            if reason == "CHECKPOINT_MISMATCH":
                abandoned = True
    if head is not None and as_of is None and not statement["issued_at"] <= int(time.time()) < statement["valid_until"]:
        return reject_all("ABSTAIN", "WITNESS_OUTSIDE_VALIDITY")
    return {**context, "receipts": results}
