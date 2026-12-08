"""Air-gap transaction requests and family-separated signatures for local custody."""

from __future__ import annotations

import argparse
from getpass import GetPassWarning, getpass
import json
from pathlib import Path
import re
import sys
import warnings

from . import founder_control
from .archive import verify_archive
from .certified_time import preview_at_head
from .codec import canonical, digest
from .crypto import SUPPORTED_ALGORITHMS, OpenSSLCrypto
from .ledger import Ledger, LedgerError, envelope, fee_sponsor_message, proof_message, tx_message
from .wallet import load_wallet, new_keys, read_json, save_wallet, write_json

REQUEST_SCHEMA = "cryptogenesis.offline-transaction.v1"
FRAGMENT_SCHEMA = "cryptogenesis.offline-fragment.v1"
_BODY_FIELDS = {"protocol", "chain_id", "kind", "actor", "nonce", "policy_version", "valid_until", "payload"}
_PROOF_KINDS = ("rotate", "recover", "set_recovery", "sponsor_account")
_ACCOUNT_KINDS = ("compute", "transfer", "register", "clear_recovery", *_PROOF_KINDS,
                  *sorted(founder_control.ACCOUNT_INTENTS))
_PURPOSES = ("authorize", "proof", "sponsor")
_COMMITMENT = re.compile(r"[0-9a-f]{96}:[0-9a-f]{96}\Z")


class CustodyError(ValueError):
    """An offline intent or key binding cannot be validated."""


def _object(value: object, keys: set[str], label: str) -> dict:
    if type(value) is not dict or set(value) != keys:
        raise CustodyError(f"invalid {label} fields")
    return value


def _commitment(value: str, label: str) -> str:
    if type(value) is not str or not _COMMITMENT.fullmatch(value):
        raise CustodyError(f"{label} must be a complete lowercase dual commitment")
    return value


def load_pinned_history(path: Path, chain_id: str, tip: str) -> Ledger:
    """The caller must obtain the supplied commitments independently of the archive."""
    return verify_archive(path, expected_chain_id=_commitment(chain_id, "chain ID"),
                          expected_tip=_commitment(tip, "terminal block"))


def _anchor(ledger: Ledger) -> dict:
    return {"chain_id": ledger.chain_id, "tip": ledger.tip, "height": ledger.height}


def _request_id(request: dict) -> str:
    return digest("offline-transaction-request", request)


def _new_policy(ledger: Ledger, policy: dict, retired: list[str], version: int, threshold: int) -> dict:
    ledger._policy(policy, retired, expected_version=version, admitted=ledger.active_algorithms)
    if policy["threshold"] < threshold:
        raise CustodyError("replacement cannot lower the family threshold")
    return policy


def _policies(ledger: Ledger, body: dict) -> tuple[dict, dict | None]:
    """Determine the account policy and the separate possession policy, if any."""
    _object(body, _BODY_FIELDS, "transaction body")
    kind, actor, payload = body["kind"], body["actor"], body["payload"]
    if type(kind) is not str or kind not in _ACCOUNT_KINDS or actor == "governance":
        raise CustodyError("offline signer accepts account operations only")
    valid_until = body["valid_until"]
    if type(valid_until) is not int:
        raise CustodyError("invalid expiry height")
    expected = ledger.transaction(kind, actor, payload, valid_for=valid_until - ledger.height)
    if canonical(body) != canonical(expected):
        raise CustodyError("transaction body does not match pinned ledger policy")
    state = ledger.state
    retired = state["retired_families"]
    if kind == "register":
        if "native_fees" in ledger.genesis:
            raise CustodyError("this chain requires sponsored registration")
        if actor in state["accounts"] or len(state["accounts"]) >= ledger.account_capacity:
            raise CustodyError("account already exists or capacity is reached at the approved head")
        policy = _object(payload, {"policy"}, "registration payload")["policy"]
        policy = _new_policy(ledger, policy, retired, 1, 2)
        ledger._ensure_distinct_keys(state, policy)
        return policy, None
    account = state["accounts"][actor]
    spending = account["policy"]
    if kind in founder_control.ACCOUNT_INTENTS:
        founder_control.review_account_intent(ledger, state, body, ledger.height + 1)
        return spending, None
    if kind in {"transfer", "sponsor_account"}:
        try:
            _, _, _, possession = ledger._payment(state, kind, actor, payload)
        except LedgerError as error:
            raise CustodyError(str(error)) from error
        if "fee_sponsor" in payload:
            return spending, state["accounts"][payload["fee_sponsor"]["account"]]["policy"]
        return spending, possession
    if kind == "compute":
        from sovereign_compute.native_sdk import simulate

        simulate(ledger, body)
        if "fee_sponsor" in payload:
            return spending, state["accounts"][payload["fee_sponsor"]["account"]]["policy"]
        return spending, None
    if kind == "clear_recovery":
        _object(payload, set(), "recovery revocation payload")
        return spending, None
    policy = _object(payload, {"policy"}, "credential update payload")["policy"]
    version = spending["version"] if kind == "set_recovery" else spending["version"] + 1
    authorization = account.get("recovery") if kind == "recover" else spending
    if authorization is None:
        raise CustodyError("account has no prepared recovery at the approved head")
    policy = _new_policy(ledger, policy, retired, version, spending["threshold"])
    if kind == "set_recovery":
        recovery_families = {SUPPORTED_ALGORITHMS[name].family for name in policy["keys"]}
        active_families = {SUPPORTED_ALGORITHMS[name].family for name in ledger.active_algorithms}
        if recovery_families != active_families:
            raise CustodyError("recovery policy requires every active family")
    ledger._ensure_distinct_keys(state, policy, account=actor, recovery=kind == "set_recovery")
    return authorization, policy


def prepare_request(ledger: Ledger, kind: str, actor: str, payload: dict, *, valid_for: int = 20) -> dict:
    body = ledger.transaction(kind, actor, payload, valid_for=valid_for)
    _policies(ledger, body)
    return {"schema": REQUEST_SCHEMA, "anchor": _anchor(ledger), "transaction": body}


def _resolve(ledger: Ledger, request: dict, approved_request: str | None = None) -> tuple[dict, dict, dict | None]:
    _object(request, {"schema", "anchor", "transaction"}, "offline request")
    if request["schema"] != REQUEST_SCHEMA or canonical(request["anchor"]) != canonical(_anchor(ledger)):
        raise CustodyError("request does not bind the independently pinned archive head")
    if approved_request is not None:
        _commitment(approved_request, "approved request")
        if _request_id(request) != approved_request:
            raise CustodyError("request does not match the independently approved commitment")
    body = request["transaction"]
    authorization, proof = _policies(ledger, body)
    return body, authorization, proof


def inspect_request(ledger: Ledger, request: dict) -> dict:
    body, authorization, proof = _resolve(ledger, request)
    sponsor = "fee_sponsor" in body["payload"] and body["kind"] in ("transfer", "compute")
    review = {}
    if body["kind"] == founder_control.DECIDE:
        review["institutional_proposal"] = founder_control.inspect(ledger, body["payload"]["decision_key"])
    return {"request_id": _request_id(request), "anchor": _anchor(ledger), "transaction": body,
            **review,
            "authorization_policy": authorization, "possession_policy": None if sponsor else proof,
            **({"fee_sponsor_policy": proof} if sponsor else {}),
            "every_authorization_key_required": body["kind"] == "register"}


def _eligible_key(ledger: Ledger, authorization: dict, proof: dict | None, purpose: str, algorithm: str) -> str:
    if type(algorithm) is not str or algorithm not in SUPPORTED_ALGORITHMS or purpose not in _PURPOSES:
        raise CustodyError("unsupported algorithm or signing purpose")
    policy = authorization if purpose == "authorize" else proof
    if policy is None or algorithm not in policy["keys"] or algorithm not in ledger.active_algorithms:
        raise CustodyError("selected key is outside the active signing policy")
    return policy["keys"][algorithm]


def _transaction_message(body: dict, purpose: str) -> bytes:
    if purpose == "authorize":
        return tx_message(body)
    if body["kind"] in ("transfer", "compute") and "fee_sponsor" in body["payload"]:
        if purpose != "sponsor":
            raise CustodyError("an explicit fee sponsorship signature is required")
        return fee_sponsor_message(body)
    if purpose != "proof":
        raise CustodyError("this transaction does not accept fee sponsorship")
    return proof_message(body)


def _receipt_message(fragment: dict) -> bytes:
    record = {name: fragment[name] for name in ("request_id", "purpose", "algorithm", "signature")}
    return b"CRYPTOGENESIS/offline-receipt/v1\x00" + canonical(record)


def sign_request(ledger: Ledger, request: dict, approved_request: str, wallet: Path,
                 algorithm: str, *, purpose: str = "authorize") -> dict:
    _commitment(approved_request, "approved request")
    body, authorization, proof = _resolve(ledger, request, approved_request)
    public_key = _eligible_key(ledger, authorization, proof, purpose, algorithm)
    keys = load_wallet(wallet, ledger.crypto, only_algorithm=algorithm)
    if keys[algorithm].public_key != public_key:
        raise CustodyError("signing key does not match the selected family policy")
    key = keys[algorithm]
    signature = ledger.crypto.sign(key, _transaction_message(body, purpose))
    fragment = {"schema": FRAGMENT_SCHEMA, "request_id": approved_request, "purpose": purpose,
                "algorithm": algorithm, "signature": signature}
    fragment["receipt"] = ledger.crypto.sign(key, _receipt_message(fragment))
    return fragment


def combine_fragments(ledger: Ledger, request: dict, approved_request: str, fragments: list[dict]) -> dict:
    _commitment(approved_request, "approved request")
    body, authorization, proof = _resolve(ledger, request, approved_request)
    if not 1 <= len(fragments) <= 2 * len(SUPPORTED_ALGORITHMS):
        raise CustodyError("invalid number of signing fragments")
    bundles = {purpose: {} for purpose in _PURPOSES}
    for fragment in fragments:
        _object(fragment, {"schema", "request_id", "purpose", "algorithm", "signature", "receipt"}, "fragment")
        if fragment["schema"] != FRAGMENT_SCHEMA or fragment["request_id"] != approved_request:
            raise CustodyError("fragment is for a different signing request")
        algorithm, purpose = fragment["algorithm"], fragment["purpose"]
        public_key = _eligible_key(ledger, authorization, proof, purpose, algorithm)
        if algorithm in bundles[purpose]:
            raise CustodyError("duplicate signing fragment")
        signature = fragment["signature"]
        if (not ledger.crypto.verify(algorithm, public_key, signature, _transaction_message(body, purpose))
                or not ledger.crypto.verify(algorithm, public_key, fragment["receipt"], _receipt_message(fragment))):
            raise CustodyError("invalid transaction or request receipt signature")
        bundles[purpose][algorithm] = signature
    transaction = envelope(body, signatures=bundles["authorize"], proof=bundles["sponsor"] or bundles["proof"])
    # Use the real state transition for threshold, balance, recovery, proof,
    # and current algorithm admission. The offline helper grants no authority.
    preview_at_head(ledger, [transaction])
    return transaction


def _pinned_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--expected-chain-id", required=True, help="independently trusted genesis commitment")
    parser.add_argument("--expected-tip", required=True, help="independently trusted exact archive tip")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("keygen", help="generate one independently held family key")
    create.add_argument("--algorithm", choices=tuple(SUPPORTED_ALGORITHMS), required=True)
    create.add_argument("--output", type=Path, required=True)
    prepare = commands.add_parser("prepare", help="make an unsigned account signing request")
    _pinned_arguments(prepare)
    prepare.add_argument("--kind", choices=_ACCOUNT_KINDS, required=True)
    prepare.add_argument("--actor", required=True)
    prepare.add_argument("--payload", type=Path, required=True, help="public JSON transaction payload")
    prepare.add_argument("--valid-for", type=int, default=20, help="transaction lifetime in blocks")
    prepare.add_argument("--output", type=Path, required=True)
    for name in ("inspect", "sign", "combine"):
        command = commands.add_parser(name)
        _pinned_arguments(command)
        command.add_argument("--request", type=Path, required=True)
        if name in ("sign", "combine"):
            command.add_argument("--approved-request", required=True, help="independently approved request ID")
            command.add_argument("--output", type=Path, required=True)
        if name == "sign":
            command.add_argument("--wallet", type=Path, required=True)
            command.add_argument("--algorithm", choices=tuple(SUPPORTED_ALGORITHMS), required=True)
            command.add_argument("--purpose", choices=_PURPOSES, default="authorize")
        if name == "combine":
            command.add_argument("--fragment", type=Path, action="append", required=True)
    status = commands.add_parser("founder-status", help="review certified TEST allocations and decisions")
    _pinned_arguments(status)
    status.add_argument("--decision-key", help="inspect the exact proposal and its effective decision")
    backup = commands.add_parser("backup", help="encrypt a private wallet into a new local file")
    backup.add_argument("--wallet", type=Path, required=True)
    backup.add_argument("--output", type=Path, required=True)
    restore = commands.add_parser("restore", help="decrypt a backup into a new private wallet file")
    restore.add_argument("--backup", type=Path, required=True)
    restore.add_argument("--output", type=Path, required=True)
    return parser


def _read_passphrase(confirm: bool) -> str:
    with warnings.catch_warnings():
        warnings.simplefilter("error", GetPassWarning)
        value = getpass("Backup passphrase: ")
        if confirm and value != getpass("Confirm backup passphrase: "):
            raise CustodyError("backup passphrases do not match")
    return value


def _dispatch(args: argparse.Namespace) -> dict:
    if args.command == "keygen":
        keys = new_keys(OpenSSLCrypto(), (args.algorithm,))
        save_wallet(args.output, keys)
        return {"algorithm": args.algorithm, "public_key": keys[args.algorithm].public_key}
    if args.command in ("backup", "restore"):
        from .backup import backup_wallet, restore_wallet

        if args.command == "backup":
            backup_wallet(args.wallet, args.output, _read_passphrase(True))
        else:
            restore_wallet(args.backup, args.output, _read_passphrase(False))
        return {"operation": args.command, "output": str(args.output)}
    ledger = load_pinned_history(args.archive, args.expected_chain_id, args.expected_tip)
    if args.command == "founder-status":
        return (founder_control.inspect(ledger, args.decision_key) if args.decision_key is not None
                else founder_control.status(ledger))
    if args.command == "prepare":
        request = prepare_request(ledger, args.kind, args.actor, read_json(args.payload), valid_for=args.valid_for)
        write_json(args.output, request)
        return inspect_request(ledger, request)
    request = read_json(args.request)
    if args.command == "inspect":
        return inspect_request(ledger, request)
    if args.command == "sign":
        fragment = sign_request(ledger, request, args.approved_request, args.wallet, args.algorithm, purpose=args.purpose)
        write_json(args.output, fragment)
        return {"request_id": fragment["request_id"], "algorithm": fragment["algorithm"], "purpose": fragment["purpose"]}
    if len(args.fragment) > 2 * len(SUPPORTED_ALGORITHMS):
        raise CustodyError("too many signing fragments")
    transaction = combine_fragments(ledger, request, args.approved_request, [read_json(path) for path in args.fragment])
    write_json(args.output, transaction)
    return {"request_id": args.approved_request, "output": str(args.output)}


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        result = _dispatch(args)
    except (ValueError, OSError, GetPassWarning, EOFError) as exc:
        print(f"Custody stopped: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
