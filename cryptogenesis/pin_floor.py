"""Guard witnessed history against a restored client directory using independent pin custodians."""

from __future__ import annotations

import argparse
from pathlib import Path
import re
import secrets
import time

from . import codec, crypto, history, history_renewal, wallet
from .ledger import PQ_ONLY_ALGORITHMS


CHALLENGE = "cryptogenesis.pin-floor-challenge.v1"
RESPONSE = "cryptogenesis.pin-floor-response.v1"
DOMAIN = b"CRYPTOGENESIS/independent-pin-floor/v1\x00"
MAX_CHALLENGE_SECONDS = 300
NONCE = re.compile(r"[0-9a-f]{64}")


def _policy(policy, expected, initial, backend):
    history._commitment(initial, "independently retained initial history policy digest")
    keys = history.validate_policy(policy, expected, backend)
    authorities = policy["witnesses"]
    if expected == initial or policy["witness_threshold"] < (2 * len(authorities)) // 3 + 1:
        raise history.HistoryError("require a separate pin policy with a greater-than-two-thirds quorum")
    if any(set(role["keys"]) != set(PQ_ONLY_ALGORITHMS) or role["threshold"] != 2
           for role in authorities.values()):
        raise history.HistoryError("each pin custodian requires the two specified PQ signature suites")
    return keys


def challenge(policy, expected, initial, *, at_unix, lifetime=60):
    _policy(policy, expected, initial, crypto.OpenSSLCrypto())
    history._integer(at_unix, 0, "challenge creation time")
    if (type(lifetime) is not int or not 1 <= lifetime <= min(MAX_CHALLENGE_SECONDS, policy["maximum_age_seconds"])
            or at_unix + lifetime > codec.MAX_INT):
        raise history.HistoryError("challenge lifetime exceeds the pinned freshness limit")
    return {"schema": CHALLENGE, "chain_id": policy["chain_id"], "pin_policy_digest": expected,
            "initial_history_policy_digest": initial, "nonce": secrets.token_hex(32),
            "issued_at": at_unix, "valid_until": at_unix + lifetime}


def _check_challenge(request, policy, expected, initial, at_unix):
    history._fields(request, ("schema", "chain_id", "pin_policy_digest", "initial_history_policy_digest",
                              "nonce", "issued_at", "valid_until"), "pin challenge")
    if (request["schema"], request["chain_id"], request["pin_policy_digest"],
        request["initial_history_policy_digest"]) != (CHALLENGE, policy["chain_id"], expected, initial):
        raise history.HistoryError("pin challenge does not match the independently pinned policies and chain")
    nonce = request["nonce"]
    if type(nonce) is not str or not NONCE.fullmatch(nonce):
        raise history.HistoryError("invalid pin challenge nonce")
    now = history._integer(at_unix, 0, "pin challenge verification time")
    issued = history._integer(request["issued_at"], 0, "pin challenge issuance")
    expires = history._integer(request["valid_until"], issued + 1, "pin challenge expiration")
    if expires - issued > min(MAX_CHALLENGE_SECONDS, policy["maximum_age_seconds"]) or not issued <= now < expires:
        raise history.HistoryError("pin challenge is expired, future-dated, or too long")


def _message(statement):
    return DOMAIN + codec.canonical(statement)


def _checked_checkpoint(state, path, initial, keys, at_unix, *, floors=()):
    # The caller holds the bootstrap and advance lock across both reads.
    pin = history_renewal.retained_checkpoint(state, at_unix=at_unix)
    audit = history_renewal.audit(state, path, initial, required_anchors=floors, independent_keys=keys)
    anchor = audit["anchor"]
    if any(pin[key] != anchor[key] for key in ("chain_id", "height", "block_id")):
        raise history.HistoryError("retained checkpoint changed during pin audit")
    return pin, anchor


def respond(state, path, policy, expected, initial, request, *, authority, keyset, at_unix):
    """Sign the proven, locally retained head with the request's short-lived nonce."""
    backend = crypto.OpenSSLCrypto()
    keys = _policy(policy, expected, initial, backend)
    _check_challenge(request, policy, expected, initial, at_unix)
    authorities = policy["witnesses"]
    if type(authority) is not str or authority not in authorities:
        raise history.HistoryError("unknown independent pin custodian")
    with history_renewal._state_lock(state):
        _, anchor = _checked_checkpoint(state, path, initial, keys, at_unix)
        if anchor["chain_id"] != request["chain_id"] or anchor["height"] < policy["minimum_height"]:
            raise history.HistoryError("retained checkpoint does not satisfy the independent pin policy")
        statement = {"schema": RESPONSE, "challenge": request, "authority": authority,
                     "anchor": anchor, "signed_at": at_unix}
        signatures = wallet.sign_message(backend, keyset, _message(statement), policy=authorities[authority])
        if set(signatures) != set(PQ_ONLY_ALGORITHMS):
            raise history.HistoryError("pin custodian wallet lacks both approved PQ credentials")
        return {"statement": statement, "signatures": signatures}


def _verify_responses(responses, request, policy, at_unix, backend):
    authorities = policy["witnesses"]
    quorum = policy["witness_threshold"]
    if not quorum <= len(responses) <= len(authorities):
        raise history.HistoryError("pin floor requires a fresh independent custodian quorum")
    floors = {}
    for response in responses:
        history._fields(response, ("statement", "signatures"), "pin response")
        statement, signatures = response["statement"], response["signatures"]
        history._fields(statement, ("schema", "challenge", "authority", "anchor", "signed_at"),
                        "pin response statement")
        if statement["schema"] != RESPONSE or statement["challenge"] != request:
            raise history.HistoryError("pin response did not sign the current challenge")
        name = statement["authority"]
        if type(name) is not str or name not in authorities or name in floors:
            raise history.HistoryError("pin response names an unknown or duplicate custodian")
        signed_at = history._integer(statement["signed_at"], request["issued_at"], "pin response signing time")
        if signed_at > at_unix or signed_at >= request["valid_until"]:
            raise history.HistoryError("pin response is future-dated or outside the challenge window")
        anchor = statement["anchor"]
        history._check_previous(anchor, anchor)
        if (anchor["chain_id"] != policy["chain_id"] or anchor["height"] < policy["minimum_height"]
                or anchor["issued_at"] > signed_at):
            raise history.HistoryError("pin response names an inadmissible checkpoint")
        history._fields(signatures, PQ_ONLY_ALGORITHMS, "pin response signatures")
        message = _message(statement)
        for algorithm, signature in signatures.items():
            if not backend.verify(algorithm, authorities[name]["keys"][algorithm], signature, message):
                raise history.HistoryError("invalid independent pin response signature")
        floors[name] = anchor
    return floors


def verify(state, path, policy, expected, initial, request, responses, *, at_unix):
    """Read-only authorization of a head independently retained by an exact quorum."""
    backend = crypto.OpenSSLCrypto()
    keys = _policy(policy, expected, initial, backend)
    _check_challenge(request, policy, expected, initial, at_unix)
    floors = _verify_responses(responses, request, policy, at_unix, backend)
    with history_renewal._state_lock(state):
        pin, anchor = _checked_checkpoint(state, path, initial, keys, at_unix, floors=floors.values())
        retained_by = _require_exact_floor(anchor, floors, policy)
    return {"verified": True, "checkpoint": pin, "checkpoint_anchor": anchor, "retained_by": retained_by,
            "pin_policy_digest": expected, "initial_history_policy_digest": initial,
            "verified_at": at_unix, "challenge_valid_until": request["valid_until"],
            "challenge_digest": codec.digest("independent-pin-floor-challenge", request)}


def _require_exact_floor(anchor, floors, policy):
    retained_by = sorted(name for name, floor in floors.items() if floor == anchor)
    if len(retained_by) < policy["witness_threshold"]:
        raise history.HistoryError("a quorum has yet to independently retain the exact proposed checkpoint")
    return retained_by


def recover(state, path, policy, expected, initial, request, responses, checkpoint, *, new_policy=None,
            renewal=None, minimum_height=None):
    """Publish a fully audited successor only after a fresh, exact-head custodian quorum."""
    at_unix = int(time.time())
    backend = crypto.OpenSSLCrypto()
    keys = _policy(policy, expected, initial, backend)
    _check_challenge(request, policy, expected, initial, at_unix)
    floors = _verify_responses(responses, request, policy, at_unix, backend)
    with history_renewal._state_lock(state) as directory:
        record, evidence, mode, previous, _ = history_renewal._prepare_advance(
            directory, checkpoint, backend, at_unix=at_unix, new_policy=new_policy,
            renewal=renewal, minimum_height=minimum_height,
        )
        retained_by = _require_exact_floor(record["anchor"], floors, policy)
        audit = history_renewal._audit(directory, path, initial, record, backend,
                                      required_anchors=floors.values(), independent_keys=keys, pending=evidence)
        expires = min(record["valid_until"], request["valid_until"])
        _recovery_freshness(at_unix, expires)
        history_renewal._save_evidence(directory, evidence)
        authorized_at = _recovery_freshness(at_unix, expires)
        wallet.write_json(directory / history_renewal.STATE_NAME, record, replace=True)
    return history_renewal._receipt(record, mode) | {
        "schema": "cryptogenesis.pin-floor-recovery.v1", "previous_anchor": previous,
        "authorized_at": authorized_at, "retained_by": retained_by, "audited_records": audit["retained_records"],
        "pin_policy_digest": expected, "initial_history_policy_digest": initial,
        "challenge_digest": codec.digest("independent-pin-floor-challenge", request),
        "challenge_valid_until": request["valid_until"],
    }


def _recovery_freshness(started, expires):
    now = history._integer(int(time.time()), started, "recovery clock moved backwards")
    if now >= expires:
        raise history.HistoryError("the recovery checkpoint or challenge expired before publication")
    return now


def _commands():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init", help="generate this custodian's separate dual-PQ wallet and public registration")
    init.add_argument("--authority", required=True)
    init.add_argument("--wallet", type=Path, required=True)
    init.add_argument("--public-output", type=Path, required=True)
    for command in ("challenge", "respond", "verify", "recover"):
        item = commands.add_parser(command)
        item.add_argument("--pin-policy", type=Path, required=True)
        item.add_argument("--pin-policy-digest", required=True)
        item.add_argument("--initial-history-policy-digest", required=True)
        if command == "challenge":
            item.add_argument("--lifetime", type=int, default=60)
        else:
            item.add_argument("archive", type=Path)
            item.add_argument("--state", type=Path, required=True)
            item.add_argument("--challenge", type=Path, required=True)
        if command == "respond":
            item.add_argument("--authority", required=True)
            item.add_argument("--wallet", type=Path, required=True)
        if command in ("verify", "recover"):
            item.add_argument("--response", type=Path, action="append", required=True)
        if command == "recover":
            item.add_argument("--checkpoint", type=Path, required=True)
            item.add_argument("--policy", type=Path, help="new witness policy for jointly approved renewal")
            item.add_argument("--renewal", type=Path, help="jointly approved witness renewal bundle")
            item.add_argument("--minimum-height", type=int)
        item.add_argument("--output", type=Path, required=command in ("challenge", "respond"))
    return parser


def main(argv=None):
    parser = _commands()
    args = parser.parse_args(argv)
    now = int(time.time())
    try:
        if args.command == "init":
            if not history._WITNESS.fullmatch(args.authority):
                raise history.HistoryError("invalid independent custodian name")
            if any(path.exists() or path.is_symlink() for path in (args.wallet, args.public_output)):
                raise history.HistoryError("choose new paths for the custodian wallet and registration")
            if args.wallet.resolve() == args.public_output.resolve():
                raise history.HistoryError("the wallet and public registration require distinct paths")
            keys = wallet.new_keys(crypto.OpenSSLCrypto(), PQ_ONLY_ALGORITHMS)
            wallet.save_wallet(args.wallet, keys)
            wallet.write_json(args.public_output, {"witness": args.authority, "threshold": 2,
                                                   "keys": {suite: key.public_key for suite, key in keys.items()}})
            return 0
        policy = wallet.read_json(args.pin_policy)
        pins = (policy, args.pin_policy_digest, args.initial_history_policy_digest)
        if args.command == "challenge":
            result = challenge(*pins, at_unix=now, lifetime=args.lifetime)
        else:
            request = (history_renewal._load_private(args.challenge) if args.command in ("verify", "recover")
                       else wallet.read_json(args.challenge))
            sources = (args.state, args.archive, *pins, request)
            if args.command == "respond":
                keyset = wallet.load_wallet(args.wallet, crypto.OpenSSLCrypto())
                result = respond(*sources, authority=args.authority, keyset=keyset, at_unix=now)
            else:
                if len(args.response) > 8:
                    raise history.HistoryError("provide at most eight responses")
                responses = [wallet.read_json(path) for path in args.response]
                if args.command == "recover":
                    result = recover(*sources, responses, wallet.read_json(args.checkpoint),
                                     new_policy=wallet.read_json(args.policy) if args.policy else None,
                                     renewal=wallet.read_json(args.renewal) if args.renewal else None,
                                     minimum_height=args.minimum_height)
                else:
                    result = verify(*sources, responses, at_unix=now)
            if args.command != "recover" and int(time.time()) >= request["valid_until"]:
                raise history.HistoryError("the pin challenge expired during the operation")
        if args.output is not None:
            wallet.write_json(args.output, result)
        if args.command in ("verify", "recover"):
            print(codec.canonical(result).decode("ascii"))
        return 0
    except (OSError, ValueError) as exc:
        parser.exit(2, f"pin floor refused: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
