"""Verify an exact governor-authorized release and topology successor before deployment."""

from hashlib import sha256
import re

from cryptogenesis.codec import canonical, digest
from cryptogenesis.ledger import LedgerError, _object
from cryptogenesis.peer_tls import read_topology
from cryptogenesis.research_storage import read_bounded
from qualification import financial_continuity


SCHEMA = "sovereign.operational-successor.v1"
DOMAIN = b"SOVEREIGN/operational-successor/v1\x00"


def policy_commitment(state):
    return digest("sovereign-current-governors-v1", state["governors"])


def message(statement):
    return DOMAIN + canonical(statement)


def verify(initial, read_seal, receipt, policy, approval, *, predecessor_pin, successor_pin,
           successor, topology, release_manifest, first_witness, **scope):
    """Check the proposed successor against the current certified governor roster.

    This public preflight does not change the active release or grant signing access.
    Operators retain the independently accepted predecessor and successor commitments.
    """
    if first_witness is None:
        raise LedgerError("operational succession requires the authenticated opening witness")
    _object(successor, {"statement", "approvals"}, "operational successor")
    statement = _object(successor["statement"], {
        "schema", "chain_id", "founding_approval", "predecessor", "checkpoint", "governors",
        "release", "topology_sha256", "release_manifest_sha256",
    }, "operational successor statement")
    commitment = digest(SCHEMA, statement)
    if (statement["schema"] != SCHEMA or commitment != successor_pin
            or not isinstance(predecessor_pin, str) or not re.fullmatch(r"[0-9a-f]{96}:[0-9a-f]{96}", predecessor_pin)
            or statement["predecessor"] != predecessor_pin):
        raise LedgerError("operational successor differs from the independently retained transition commitments")

    authorized, current, state, opening = financial_continuity._authenticate(
        initial, read_seal, receipt, policy, approval, first_witness=first_witness, **scope,
    )
    if current["issued_at"] < opening["issued_at"]:
        raise LedgerError("the operational checkpoint predates the authenticated opening witness")
    snapshot = {field: current[field] for field in ("height", "block_id", "state_root")}
    if (statement["chain_id"] != authorized.chain_id or statement["founding_approval"] != authorized.approval_id
            or statement["checkpoint"] != snapshot or statement["governors"] != policy_commitment(state)):
        raise LedgerError("operational succession must use the exact witnessed state and current governor policies")
    release = statement["release"]
    if type(release) is not str or not re.fullmatch(r"[0-9a-f]{40}", release):
        raise LedgerError("operational succession requires an exact release source")
    if sha256(read_bounded(release_manifest, 8 * 1024 * 1024)).hexdigest() != statement["release_manifest_sha256"]:
        raise LedgerError("the supplied release manifest differs from the governor-approved bytes")
    view = read_topology(topology, statement["topology_sha256"], authorized.chain_id)
    if view.endpoints.keys() != state["validators"].keys() or not view.observer_pins:
        raise LedgerError("the successor topology must cover the certified validator roster and independent observation")

    governors = state["governors"]
    approvals = _object(successor["approvals"], label="operational governor approvals")
    if not governors or not approvals.keys() <= governors.keys() or len(approvals) < 2 * len(governors) // 3 + 1:
        raise LedgerError("operational succession requires the certified governor quorum")
    for name, signatures in approvals.items():
        initial._authorize(governors[name], signatures, message(statement), state["retired_families"],
                           exclude_retired=True)
    return {
        "schema": "sovereign.operational-successor-readback.v1",
        "successor": commitment, "chain_id": authorized.chain_id, "checkpoint": snapshot,
        "release": release, "topology_sha256": statement["topology_sha256"],
        "release_manifest_sha256": statement["release_manifest_sha256"], "verified_governors": len(approvals),
    }
