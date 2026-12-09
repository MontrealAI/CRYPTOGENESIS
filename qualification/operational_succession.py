"""Verify an exact governor-authorized release and topology successor before deployment."""

from argparse import ArgumentParser
from base64 import b64encode
from hashlib import sha256
from pathlib import Path
import re
from time import time

from cryptogenesis import founder_authority, reserve_mandates
from cryptogenesis.codec import canonical, digest
from cryptogenesis.ledger import LedgerError, _object
from cryptogenesis.peer_tls import read_topology
from cryptogenesis.research_storage import read_bounded
from cryptogenesis.wallet import read_json
from qualification import deployment_runtime, financial_continuity
from qualification.founding_monetary_rehearsal import VerifyOnlyCrypto
from qualification.unified_rules import StandardNativeLedger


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

    authorized, current, ledger, opening = financial_continuity._authenticate(
        initial, read_seal, receipt, policy, approval, first_witness=first_witness, **scope,
    )
    state = ledger._state
    if current["issued_at"] < opening["issued_at"]:
        raise LedgerError("the operational checkpoint predates the authenticated opening witness")
    snapshot = {field: current[field] for field in ("height", "block_id", "state_root")}
    if (statement["chain_id"] != authorized.chain_id or statement["founding_approval"] != authorized.approval_id
            or statement["checkpoint"] != snapshot or statement["governors"] != policy_commitment(state)):
        raise LedgerError("operational succession must use the exact witnessed state and current governor policies")
    release = statement["release"]
    if type(release) is not str or not re.fullmatch(r"[0-9a-f]{40}", release):
        raise LedgerError("operational succession requires an exact release source")
    founder = state.get(founder_authority.FIELD)
    deployable = founder is not None and reserve_mandates.FIELD in founder
    if deployable:
        if ledger.compute_config() is not None:
            raise LedgerError("operational deployment requires separate application upgrade admission")
        manifest = financial_continuity.verify_deployment_manifest(
            release_manifest, release, statement["release_manifest_sha256"],
        )
        if deployment_runtime.approvals(release_manifest, manifest).keys() != state["validators"].keys():
            raise LedgerError("operational deployment requires an approved runtime for every certified validator")
    elif sha256(read_bounded(release_manifest, 8 * 1024 * 1024)).hexdigest() != statement["release_manifest_sha256"]:
        raise LedgerError("the supplied release manifest differs from the governor-approved bytes")
    view = read_topology(topology, statement["topology_sha256"], authorized.chain_id)
    if view.endpoints.keys() != state["validators"].keys() or not view.observer_pins:
        raise LedgerError("the successor topology must cover the certified validator roster and independent observation")

    if founder is not None:
        founder_authority.verify_operational_successor(state, statement)
    governors = state["governors"]
    approvals = _object(successor["approvals"], label="operational governor approvals")
    if not governors or not approvals.keys() <= governors.keys() or len(approvals) < 2 * len(governors) // 3 + 1:
        raise LedgerError("operational succession requires the certified governor quorum")
    for name, signatures in approvals.items():
        initial._authorize(governors[name], signatures, message(statement), state["retired_families"],
                           exclude_retired=True)
    readback = {
        "schema": "sovereign.operational-successor-readback.v1",
        "successor": commitment, "chain_id": authorized.chain_id, "checkpoint": snapshot,
        "release": release, "topology_sha256": statement["topology_sha256"],
        "release_manifest_sha256": statement["release_manifest_sha256"], "verified_governors": len(approvals),
    }
    if deployable:
        action = {"kind": founder_authority.SUCCESSOR, **{key: statement[key] for key in founder_authority.SUCCESSOR_FIELDS}}
        payload = {"decision": founder_authority.ACTIVATE_SUCCESSOR, "parent": ledger.tip, "action": action}
        body = ledger.transaction(founder_authority.KIND, founder["identity"], payload, valid_for=1)
        readback["native_activation"] = {
            "body": body, "message_b64": b64encode(founder_authority.message(body)).decode("ascii"),
        }
    return readback


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--genesis", type=Path, required=True)
    parser.add_argument("--chain-id", required=True, help="independently retained genesis commitment")
    parser.add_argument("--admission", type=Path, required=True, help="authenticated financial admission directory")
    parser.add_argument("--observation", type=Path, required=True, help="public commissioning and observation directory")
    parser.add_argument("--opening-witness-pin", required=True, help="independently retained opening witness policy")
    parser.add_argument("--current-witness-pin", required=True, help="independently retained current witness policy")
    parser.add_argument("--minimum-height", type=int, default=1, help="independently retained certified height floor")
    parser.add_argument("--previous-checkpoint", type=Path, help="independently retained observation anchor")
    parser.add_argument("--predecessor-pin", required=True, help="independently retained deployment commitment")
    parser.add_argument("--successor-pin", required=True, help="independently retained successor statement commitment")
    parser.add_argument("--successor", type=Path, required=True, help="governor-signed successor JSON")
    parser.add_argument("--topology", type=Path, required=True, help="proposed successor topology")
    parser.add_argument("--release-manifest", type=Path, required=True, help="exact proposed successor release manifest")
    args = parser.parse_args(argv)
    try:
        initial = StandardNativeLedger(read_json(args.genesis), VerifyOnlyCrypto())
        if initial.chain_id != args.chain_id:
            raise LedgerError("genesis differs from the independent chain identity")
        if args.minimum_height < 1:
            raise LedgerError("the certified height floor must be positive")
        inputs = financial_continuity.witnessed_inputs(
            initial, args.admission, args.observation, at_unix=int(time()),
            opening_witness_pin=args.opening_witness_pin, witness_pin=args.current_witness_pin,
            minimum_height=args.minimum_height,
            previous_checkpoint=read_json(args.previous_checkpoint) if args.previous_checkpoint else None,
        )
        result = verify(
            initial, **inputs, predecessor_pin=args.predecessor_pin, successor_pin=args.successor_pin,
            successor=read_json(args.successor), topology=args.topology, release_manifest=args.release_manifest,
        )
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.exit(2, f"{exc}\n")
    print(canonical(result).decode("utf-8"))


if __name__ == "__main__":
    main()
