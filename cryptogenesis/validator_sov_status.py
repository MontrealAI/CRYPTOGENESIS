"""Inspect witnessed dynamic SOV roster evidence without opening a signer."""

from contextlib import closing
from pathlib import Path
from time import time

from . import history as witnesses
from .ledger import (
    LedgerError, PQ_ONLY_ALGORITHMS, SOV_DYNAMIC_ROSTER_OPERATION, SOV_DYNAMIC_ROSTER_PROFILE,
    _identifier, block_id,
)
from .wallet import read_json
from qualification.cryptographic_continuity_status import assess
from qualification.native_history import NativeHistory, restore, seal_reader
from qualification.unified_network import StandardCrypto


ACTIONS = ("join", "retire", "replace", "recover")
DISPLAY_TITLE = "SOVEREIGN Ω vΩ.∞ — GENESIS TRANSCENDENCE ∞"
PROFILE = "sovereign.dynamic-sov-validator-readback.v1"


def _role_change(change, role):
    kind = change["kind"]
    if kind == "replace":
        if change["incoming"] == role:
            return "replacement_in"
        if change["operator"] == role:
            return "replacement_out"
    elif kind in ("add", "retire", "rotate") and change["operator"] == role:
        return kind
    return None


def verify(evidence, chain_id, witness_pin, role, *, action="join", previous=None, destination=None, clock=time):
    """Verify a fresh independently pinned checkpoint and its complete native ancestry."""
    role = _identifier(role, "validator role")
    if action not in ACTIONS or (destination is not None and action != "recover"):
        raise LedgerError("choose the matching validator evidence action")
    witnesses._commitment(chain_id, "independently retained chain ID")
    evidence = Path(evidence).resolve(strict=True)
    seals = evidence / "seals"
    if seals.is_symlink() or not seals.is_dir():
        raise LedgerError("choose public evidence with its own regular seals directory")
    genesis = read_json(evidence / "genesis.json")
    if (type(genesis) is not dict or genesis.get("validator_capacity") != SOV_DYNAMIC_ROSTER_PROFILE
            or genesis.get("native_asset") != {"symbol": "SOV", "decimals": 9}):
        raise LedgerError("this observer requires the distinct dynamic native SOV profile")
    if destination is not None:
        destination = Path(destination)
        if (destination.parent.resolve(strict=True) / destination.name).is_relative_to(evidence):
            raise LedgerError("choose a new observer destination outside the public evidence")
    policy = read_json(evidence / "current-witness-policy.json")
    bundle = read_json(evidence / "current-checkpoint.json")
    backend = StandardCrypto()
    checkpoint, witness_keys = witnesses.authenticate(
        policy, witness_pin, bundle, at_unix=int(clock()), previous=previous, backend=backend,
    )
    if checkpoint["chain_id"] != chain_id:
        raise LedgerError("the witnessed checkpoint belongs to another independently retained chain")
    witnesses.require_dual_family_witnesses(policy)
    source = seal_reader(seals)
    events = {}
    last_cosigned = None

    def observe(block):
        nonlocal last_cosigned
        body = block["body"]
        if role in block["certificate"]:
            last_cosigned = body["height"]
        for item in body["transactions"]:
            transaction = item["body"]
            if transaction["kind"] == SOV_DYNAMIC_ROSTER_OPERATION:
                operation = _role_change(transaction["payload"]["change"], role)
                if operation is not None:
                    events[operation] = {"kind": operation, "height": body["height"], "block": block_id(body),
                                         "parent": body["parent_hash"], "previous_epoch": transaction["policy_version"]}

    with closing(NativeHistory(genesis, chain_id, source, retain_blocks=False,
                               backend=backend, witness_keys=witness_keys)) as reader:
        if previous is not None:
            retained, _ = reader.advance(previous["height"], previous["block_id"], apply=observe)
            if retained.state_commitment() != previous["state_root"]:
                raise LedgerError("history does not reproduce the retained checkpoint state")
        current, _ = reader.advance(checkpoint["height"], checkpoint["block_id"], apply=observe)
        if current.state_commitment() != checkpoint["state_root"]:
            raise LedgerError("history does not reproduce the current witnessed state")
        verified_at = int(clock())
        witnesses.validate_statement(bundle["statement"], policy, witness_pin, at_unix=verified_at,
                                     minimum_height=checkpoint["height"])
        state = current.state
        roster_status = ("assigned" if role in state["validators"] else
                         "retired" if role in state["retired_validators"] else "absent")

    scenarios = {algorithm: assess(current, (algorithm,)) for algorithm in PQ_ONLY_ALGORITHMS}
    if destination is not None:
        with closing(NativeHistory(genesis, chain_id, source, retain_blocks=False,
                                   backend=backend, witness_keys=witness_keys)) as recovery:
            restore(recovery, checkpoint["height"], checkpoint["block_id"], destination)

    event_kinds = {"join": ("add",), "retire": ("retire",),
                   "replace": ("replacement_in", "replacement_out"), "recover": ()}
    selected = max((events[kind] for kind in event_kinds[action] if kind in events),
                   key=lambda event: event["height"], default=None)
    action_needed = selected is not None or (action == "join" and roster_status != "absent") or destination is not None
    return {
        "schema": PROFILE, "scope": "witnessed-roster-readback", "role": role, "action": action,
        "status": "action_needed" if action_needed else "pending",
        "checkpoint": checkpoint, "checkpoint_valid_until": bundle["statement"]["valid_until"],
        "verified_at": verified_at,
        "roster_status": roster_status, "roster_size": current.validator_count, "quorum": current.quorum,
        "transition": selected, "last_cosigned_height": last_cosigned,
        "signature_continuity": {
            "scope": "modeled-family-loss-at-witnessed-checkpoint",
            "scenarios": scenarios,
            "owner_backup_verified": False, "operator_pause_verified": False, "qualified_recovery_verified": False,
        },
        "public_state_restored": destination is not None, "physical_signer_verified": False,
        "live_transport_verified": False, "production_voting_authorized": False,
    }
