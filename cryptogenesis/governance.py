"""Detached approval and replacement-key proof for certified governance."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from .certified_time import preview_at_head
from .codec import canonical, digest
from .crypto import SUPPORTED_ALGORITHMS
from .custody import _anchor, _commitment, _object, _pinned_arguments, load_pinned_history
from .ledger import SOV_DYNAMIC_ROSTER_OPERATION, Ledger, envelope, proof_message, tx_message
from .wallet import load_wallet, read_json, write_json

REQUEST_SCHEMA = "cryptogenesis.offline-governance.v1"
FRAGMENT_SCHEMA = "cryptogenesis.offline-governance-fragment.v1"
OPERATIONS = ("commission_instrument", "cancel_instrument", "grow_commission_pages", "budget_disbursement", "commission_contribution", "treasury_disbursement", "retire_family", "admit_reserve", "rotate_validator", "replace_validator",
              "rotate_governor", "replace_governor", "set_validator_payee", "advance_profile", "admit_capability",
              "add_validator", "retire_validator", SOV_DYNAMIC_ROSTER_OPERATION)
_POSSESSION = {"admit_capability": "component", "advance_profile": "stage", "rotate_validator": "validator", "replace_validator": "incoming",
               "rotate_governor": "governor", "replace_governor": "incoming", "set_validator_payee": "payee",
               "add_validator": "incoming"}
PURPOSES = ("approve", "proof")
FRAGMENT_FIELDS = {"schema", "request_id", "validator", "algorithm", "purpose", "signature", "receipt"}


def prepare_request(ledger: Ledger, operation: str, payload: dict, *, valid_for: int = 20) -> dict:
    body = ledger.transaction(operation, "governance", payload, valid_for=valid_for)
    ledger.governance_requirements(body)
    return {"schema": REQUEST_SCHEMA, "anchor": _anchor(ledger), "transaction": body}


def _resolve(ledger: Ledger, request: dict, approved_request: str | None = None):
    _object(request, {"schema", "anchor", "transaction"}, "governance request")
    if request["schema"] != REQUEST_SCHEMA or canonical(request["anchor"]) != canonical(_anchor(ledger)):
        raise ValueError("governance request does not match the independently pinned history")
    request_id = digest("offline-governance-request", request)
    if approved_request is not None and _commitment(approved_request, "approved request") != request_id:
        raise ValueError("governance request does not match the independently approved commitment")
    body = request["transaction"]
    return request_id, body, ledger.governance_requirements(body)


def inspect_request(ledger: Ledger, request: dict) -> dict:
    request_id, body, requirements = _resolve(ledger, request)
    return {"request_id": request_id, "anchor": _anchor(ledger), "transaction": body, **requirements}


def _eligible_key(ledger, body, requirements, validator, algorithm, purpose):
    if type(validator) is not str or type(algorithm) is not str or algorithm not in ledger.active_algorithms:
        raise ValueError("unknown validator or inactive signing algorithm")
    if purpose == "approve":
        if validator not in requirements["validators"]:
            raise ValueError("unknown validator for current quorum approval")
        if SUPPORTED_ALGORITHMS[algorithm].family in requirements["excluded_families"]:
            raise ValueError("governance approval requires a surviving family")
        policy = requirements["validators"][validator]
    elif purpose == "proof" and body["kind"] in ("commission_instrument", "cancel_instrument"):
        from . import frontier_institution as inst
        expected = (ledger.genesis["contribution_pool"]["account"] if body["kind"] == inst.ISSUE else
                    inst._lookup(ledger.genesis, ledger.state, body["payload"]["job"])[1]["worker"])
        if validator != expected or requirements["possession_policy"] is None:
            raise ValueError("instrument proof requires its designated signatory")
        policy = requirements["possession_policy"]
    elif purpose == "proof" and body["kind"] == "commission_contribution" and body["payload"].get("funding") == "sponsored":
        if validator != ledger.genesis["contribution_pool"]["account"]:
            raise ValueError("the proof signer must be the enrolled contribution pool custodian")
        policy = requirements["possession_policy"]
    elif purpose == "proof" and body["kind"] in ("treasury_disbursement", "budget_disbursement"):
        from .monetary_treasury import source_account
        if validator != source_account(ledger.genesis, body["kind"], body["payload"]):
            raise ValueError("the proof signer must be the enrolled treasury custodian")
        policy = requirements["possession_policy"]
    elif purpose == "proof" and body["kind"] in _POSSESSION:
        target = _POSSESSION[body["kind"]]
        if body["payload"][target] != validator:
            raise ValueError("the signing purpose does not match this validator operation")
        policy = requirements["possession_policy"]
    else:
        raise ValueError("the signing purpose does not match this validator operation")
    if algorithm not in policy["keys"]:
        raise ValueError("the selected algorithm is absent from the required policy")
    return policy["keys"][algorithm]


def _message(body, purpose):
    return tx_message(body) if purpose == "approve" else proof_message(body)


def _receipt_message(fragment):
    return b"CRYPTOGENESIS/offline-governance-receipt/v1\x00" + canonical({
        field: fragment[field] for field in FRAGMENT_FIELDS - {"receipt"}
    })


def sign_request(ledger: Ledger, request: dict, approved_request: str, wallet: Path,
                 validator: str, algorithm: str, *, purpose: str = "approve") -> dict:
    _commitment(approved_request, "approved request")
    _, body, requirements = _resolve(ledger, request, approved_request)
    expected = _eligible_key(ledger, body, requirements, validator, algorithm, purpose)
    key = load_wallet(wallet, ledger.crypto).get(algorithm)
    if key is None or key.public_key != expected:
        raise ValueError("local key does not match the selected validator and policy")
    fragment = {"schema": FRAGMENT_SCHEMA, "request_id": approved_request, "validator": validator,
                "purpose": purpose, "algorithm": algorithm, "signature": ledger.crypto.sign(key, _message(body, purpose))}
    fragment["receipt"] = ledger.crypto.sign(key, _receipt_message(fragment))
    return fragment


def combine_fragments(ledger: Ledger, request: dict, approved_request: str, fragments: list[dict], *,
                      roster_proof: dict | None = None) -> dict:
    _commitment(approved_request, "approved request")
    _, body, requirements = _resolve(ledger, request, approved_request)
    maximum = (len(requirements["validators"]) + 1) * len(ledger.active_algorithms)
    if type(fragments) is not list or not 1 <= len(fragments) <= maximum:
        raise ValueError("invalid number of governance fragments")
    approvals, proof = {}, {}
    for fragment in fragments:
        _object(fragment, FRAGMENT_FIELDS, "governance fragment")
        if fragment["schema"] != FRAGMENT_SCHEMA or fragment["request_id"] != approved_request:
            raise ValueError("governance fragment belongs to a different request")
        validator, algorithm, purpose = (fragment[field] for field in ("validator", "algorithm", "purpose"))
        public_key = _eligible_key(ledger, body, requirements, validator, algorithm, purpose)
        bundle = approvals.setdefault(validator, {}) if purpose == "approve" else proof
        if algorithm in bundle:
            raise ValueError("duplicate governance fragment")
        signature = fragment["signature"]
        if (not ledger.crypto.verify(algorithm, public_key, signature, _message(body, purpose))
                or not ledger.crypto.verify(algorithm, public_key, fragment["receipt"], _receipt_message(fragment))):
            raise ValueError("invalid governance signature or request receipt")
        bundle[algorithm] = signature
    if body["kind"] == SOV_DYNAMIC_ROSTER_OPERATION:
        from .dynamic_sov_roster import proof_fields

        _object(roster_proof, proof_fields(body), "separately signed dynamic roster proof")
        proof = roster_proof
    elif roster_proof is not None:
        raise ValueError("unexpected dynamic roster proof for this governance operation")
    transaction = envelope(body, proof=proof, approvals=approvals)
    preview_at_head(ledger, [transaction])
    return transaction


def _parse(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prepare = commands.add_parser("prepare", help="build a public governance request")
    _pinned_arguments(prepare)
    prepare.add_argument("--operation", choices=OPERATIONS, required=True)
    prepare.add_argument("--payload", type=Path, required=True)
    prepare.add_argument("--valid-for", type=int, default=20)
    prepare.add_argument("--output", type=Path, required=True)
    for name in ("inspect", "sign", "combine"):
        sub = commands.add_parser(name)
        _pinned_arguments(sub)
        sub.add_argument("--request", type=Path, required=True)
        if name != "inspect":
            sub.add_argument("--approved-request", required=True)
            sub.add_argument("--output", type=Path, required=True)
        if name == "sign":
            sub.add_argument("--wallet", type=Path, required=True)
            sub.add_argument("--validator", required=True)
            sub.add_argument("--algorithm", choices=tuple(SUPPORTED_ALGORITHMS), required=True)
            sub.add_argument("--purpose", choices=PURPOSES, default="approve")
        if name == "combine":
            sub.add_argument("--fragment", type=Path, required=True, action="append")
            sub.add_argument("--roster-proof", type=Path, help="separately signed exact-parent roster proof")
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = _parse(argv)
    try:
        chain = load_pinned_history(args.archive, args.expected_chain_id, args.expected_tip)
        if args.command == "prepare":
            request = prepare_request(chain, args.operation, read_json(args.payload), valid_for=args.valid_for)
            result = inspect_request(chain, request)
            write_json(args.output, request)
        else:
            request = read_json(args.request)
            if args.command == "inspect":
                result = inspect_request(chain, request)
            elif args.command == "sign":
                fragment = sign_request(chain, request, args.approved_request, args.wallet, args.validator,
                                        args.algorithm, purpose=args.purpose)
                write_json(args.output, fragment)
                result = {field: fragment[field] for field in ("request_id", "validator", "algorithm", "purpose")}
            else:
                if len(args.fragment) > (chain.validator_count + 1) * len(chain.active_algorithms):
                    raise ValueError("too many approval fragments")
                proof = read_json(args.roster_proof) if args.roster_proof is not None else None
                transaction = combine_fragments(chain, request, args.approved_request,
                                                [read_json(path) for path in args.fragment], roster_proof=proof)
                write_json(args.output, transaction)
                result = {"request_id": args.approved_request, "output": str(args.output)}
    except (ValueError, OSError) as exc:
        print(f"Governance stopped: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
