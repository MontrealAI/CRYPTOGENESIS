"""Independently authenticated checkpoints and portable custody-data snapshots."""

from __future__ import annotations

import argparse
import hmac
from pathlib import Path
import re
import time

from . import archive, codec, crypto, wallet

POLICY = "cryptogenesis.checkpoint-policy.v1"
STATEMENT = "cryptogenesis.checkpoint-statement.v1"
BUNDLE = "cryptogenesis.checkpoint-bundle.v1"
FRAGMENT = "cryptogenesis.checkpoint-approval.v1"
ANCHOR = "cryptogenesis.retained-anchor.v1"
SNAPSHOT = "cryptogenesis.custody-snapshot.v1"
_DIGEST = re.compile(r"[0-9a-f]{96}:[0-9a-f]{96}")
_WITNESS = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")


class HistoryError(ValueError):
    """The independent trust policy or authenticated history did not validate."""


def _fields(value, fields, label):
    if type(value) is not dict or set(value) != set(fields):
        raise HistoryError(f"invalid {label} fields")


def _integer(value, minimum, label):
    if type(value) is not int or not minimum <= value <= codec.MAX_INT:
        raise HistoryError(f"invalid {label}")
    return value


def _commitment(value, label):
    if type(value) is not str or not _DIGEST.fullmatch(value):
        raise HistoryError(f"invalid {label}")


def policy_digest(policy):
    return codec.digest("checkpoint-witness-policy", policy)


def checkpoint_message(statement):
    return b"CRYPTOGENESIS/checkpoint/v1\x00" + codec.canonical(statement)


def validate_policy(policy, expected_digest, backend):
    """Check the exact out-of-band policy commitment and distinct witness keys."""
    _fields(policy, ("schema", "chain_id", "version", "witness_threshold", "witnesses",
                     "minimum_height", "maximum_age_seconds"), "checkpoint witness policy")
    if policy["schema"] != POLICY:
        raise HistoryError("unknown checkpoint witness policy schema")
    _commitment(expected_digest, "independently trusted witness policy digest")
    if not hmac.compare_digest(policy_digest(policy), expected_digest):
        raise HistoryError("witness policy does not match the independently trusted digest")
    _commitment(policy["chain_id"], "chain commitment")
    _integer(policy["version"], 1, "witness policy version")
    _integer(policy["minimum_height"], 1, "witness policy minimum height")
    _integer(policy["maximum_age_seconds"], 1, "witness policy maximum age")
    witnesses = policy["witnesses"]
    if type(witnesses) is not dict or not 2 <= len(witnesses) <= 8:
        raise HistoryError("witness policy requires two to eight witnesses")
    quorum = _integer(policy["witness_threshold"], len(witnesses) // 2 + 1, "witness quorum")
    if quorum > len(witnesses):
        raise HistoryError("witness quorum exceeds the witness count")
    known_keys = set()
    for name, configuration in witnesses.items():
        if type(name) is not str or not _WITNESS.fullmatch(name):
            raise HistoryError("invalid witness identity")
        _fields(configuration, ("threshold", "keys"), "witness credential policy")
        keys = configuration["keys"]
        if type(keys) is not dict or len(keys) < 2:
            raise HistoryError("each witness needs at least two registered signature families")
        threshold = _integer(configuration["threshold"], 2, "witness family threshold")
        if threshold > len(keys):
            raise HistoryError("witness family threshold exceeds its key count")
        families = set()
        for algorithm, key in keys.items():
            spec = crypto.ALGORITHMS.get(algorithm)
            if spec is None or spec.family in families or not backend.validate_public_key(algorithm, key):
                raise HistoryError("invalid witness public key or duplicate witness family")
            if key in known_keys:
                raise HistoryError("a checkpoint key is reused across witness roles")
            families.add(spec.family)
            known_keys.add(key)
    return known_keys


def validate_statement(statement, policy, expected_digest, *, at_unix, minimum_height):
    _fields(statement, ("schema", "chain_id", "policy_digest", "policy_version", "height",
                        "block_id", "state_root", "issued_at", "valid_until"), "checkpoint statement")
    if statement["schema"] != STATEMENT or statement["chain_id"] != policy["chain_id"]:
        raise HistoryError("checkpoint belongs to another chain or protocol")
    if statement["policy_digest"] != expected_digest or type(statement["policy_version"]) is not int \
            or statement["policy_version"] != policy["version"]:
        raise HistoryError("checkpoint witness policy version or commitment does not match")
    height = _integer(minimum_height, 0, "operator minimum height")
    _integer(statement["height"], max(height, policy["minimum_height"]), "checkpoint height")
    _commitment(statement["block_id"], "checkpoint block ID")
    _commitment(statement["state_root"], "checkpoint state root")
    now = _integer(at_unix, 0, "verification time")
    issued = _integer(statement["issued_at"], 0, "checkpoint issuance time")
    expires = _integer(statement["valid_until"], issued + 1, "checkpoint expiration time")
    if expires - issued > policy["maximum_age_seconds"]:
        raise HistoryError("checkpoint lifetime exceeds the independently pinned freshness policy")
    if not issued <= now < expires:
        raise HistoryError("checkpoint is expired or issued in the future")


def retained_anchor(statement):
    return {key: statement[key] for key in ("chain_id", "policy_digest", "policy_version", "height",
                                            "block_id", "state_root", "issued_at")} | {"schema": ANCHOR}


def _check_previous(current, previous):
    if previous is None:
        return
    _fields(previous, ("schema", "chain_id", "policy_digest", "policy_version", "height",
                       "block_id", "state_root", "issued_at"), "locally retained checkpoint anchor")
    if previous["schema"] != ANCHOR or previous["chain_id"] != current["chain_id"]:
        raise HistoryError("locally retained checkpoint is for a different chain")
    for field in ("policy_digest", "block_id", "state_root"):
        _commitment(previous[field], "retained " + field)
    _integer(previous["policy_version"], 1, "retained witness policy version")
    _integer(previous["height"], 1, "retained height")
    _integer(previous["issued_at"], 0, "retained issuance time")
    if current["policy_version"] < previous["policy_version"] or (
        current["policy_version"] == previous["policy_version"] and
        current["policy_digest"] != previous["policy_digest"]
    ):
        raise HistoryError("checkpoint witness policy rollback or same-version substitution")
    if current["height"] < previous["height"] or current["issued_at"] < previous["issued_at"]:
        raise HistoryError("checkpoint rolls back the locally retained height or issuance time")
    if current["height"] == previous["height"] and any(
        current[field] != previous[field] for field in ("block_id", "state_root")
    ):
        raise HistoryError("checkpoint conflicts with locally retained history")


def authenticate(policy, expected_digest, bundle, *, at_unix, minimum_height=0,
                 previous=None, backend=None):
    """Authenticate a checkpoint through an independently pinned policy, before replay."""
    backend = backend if backend is not None else crypto.OpenSSLCrypto()
    witness_keys = validate_policy(policy, expected_digest, backend)
    _fields(bundle, ("schema", "statement", "approvals"), "checkpoint bundle")
    if bundle["schema"] != BUNDLE:
        raise HistoryError("unknown checkpoint bundle schema")
    statement = bundle["statement"]
    validate_statement(statement, policy, expected_digest, at_unix=at_unix,
                       minimum_height=minimum_height)
    anchor = retained_anchor(statement)
    _check_previous(anchor, previous)
    verify_approvals(policy, bundle["approvals"], checkpoint_message(statement), backend)
    return anchor, witness_keys


def verify_approvals(policy, approvals, message, backend):
    """Check both identity and family thresholds under an already validated policy."""
    witnesses = policy["witnesses"]
    if type(approvals) is not dict or not policy["witness_threshold"] <= len(approvals) <= len(witnesses):
        raise HistoryError("checkpoint did not reach the independent witness quorum")
    for name, signatures in approvals.items():
        if name not in witnesses or type(signatures) is not dict:
            raise HistoryError("unknown witness or invalid signature bundle")
        configuration = witnesses[name]
        if not configuration["threshold"] <= len(signatures) <= len(configuration["keys"]):
            raise HistoryError("witness did not reach its signature family threshold")
        for algorithm, signature in signatures.items():
            if algorithm not in configuration["keys"] or not backend.verify(
                algorithm, configuration["keys"][algorithm], signature, message
            ):
                raise HistoryError("checkpoint witness signature verification failed")


def require_dual_family_witnesses(policy):
    """Enforce the dynamic SOV witness requirement after authenticating the policy."""
    from .ledger import PQ_ONLY_ALGORITHMS

    algorithms = set(PQ_ONLY_ALGORITHMS)
    if any(entry["threshold"] != len(algorithms) or set(entry["keys"]) != algorithms
           for entry in policy["witnesses"].values()):
        raise HistoryError("dynamic native SOV readback requires both post-quantum witness families")


def _check_capability_review_roles(genesis, witness_keys):
    reviewers = genesis.get("evolution_registry", {}).get("reviewers", {})
    if any(key in witness_keys for policy in reviewers.values() for key in policy["keys"].values()):
        raise HistoryError("a checkpoint witness key is reserved for capability review")


def _check_no_role_overlap(state, witness_keys):
    policies = list(state["validators"].values())
    policies.extend(state.get("governors", {}).values())
    policies.extend(state.get("validator_roster_reviewers", {}).values())
    committee = state.get("validator_committee_handoff", {})
    policies.extend(committee.get("entropy_reviewers", {}).values())
    authority = state.get("founder_authority")
    if authority is not None:
        from .founder_continuity import policies as continuity_policies

        policies.append(authority["policy"])
        policies.extend(continuity_policies(authority))
        contingency = authority.get("contingency")
        if contingency is not None:
            policies.extend((contingency["policy"], contingency["witness_policy"]))
    from .native_accounts import Accounts
    accounts = state["accounts"]
    if isinstance(accounts, Accounts):
        if any(accounts.credential(key) is not None for key in witness_keys):
            raise HistoryError("a checkpoint witness key is reused by a ledger role")
    else:
        for account in accounts.values():
            policies.append(account["policy"])
            if "recovery" in account:
                policies.append(account["recovery"])
    if any(witness_keys.intersection(policy["keys"].values()) for policy in policies):
        raise HistoryError("a checkpoint witness key is reused by a ledger role")
    reservations = state.get("validator_registry_reservations", {})
    if reservations:
        fingerprints = {codec.digest("revoked-validator-key", key) for key in witness_keys}
        if any(fingerprints.intersection(row["key_fingerprints"]) for row in reservations.values()):
            raise HistoryError("a checkpoint witness key is reserved by the validator registry")


def _observes_history(witness_keys, *anchors):
    positions = {anchor["height"]: anchor for anchor in anchors if anchor is not None}

    def observe(ledger, block):
        _check_capability_review_roles(ledger._genesis, witness_keys)
        state = ledger._state
        _check_no_role_overlap(state, witness_keys)
        if block is not None:
            for transaction in block["body"]["transactions"]:
                body = transaction["body"]
                payload = body["payload"]
                policies = ([row["policy"] for row in payload["accounts"]]
                            if body["kind"] == "sponsor_accounts" else [payload.get("policy")])
                if body["kind"] == "founder_decision" and payload["decision"] == "designate_contingency":
                    policies.append(payload["witness_policy"])
                if body["kind"] == "founder_decision" and payload["decision"] == "enroll_contingency":
                    plan = payload["designation"]
                    policies.extend((plan["policy"], plan["witness_policy"]))
                if any(policy and witness_keys.intersection(policy["keys"].values()) for policy in policies):
                    raise HistoryError("a checkpoint witness key entered a ledger policy within a block")
        expected = positions.get(ledger.height)
        if expected is not None and (ledger.tip != expected["block_id"]
                                     or ledger.state_commitment(state) != expected["state_root"]):
            raise HistoryError("replayed history does not match the independently witnessed commitment")
    return observe


def verify_history(path, policy, expected_digest, bundle, *, at_unix, minimum_height=0,
                   previous=None, backend=None):
    """Replay the complete canonical archive and require its terminal head to be witnessed."""
    backend = backend if backend is not None else crypto.OpenSSLCrypto()
    anchor, witness_keys = authenticate(policy, expected_digest, bundle, at_unix=at_unix,
                                        minimum_height=minimum_height, previous=previous, backend=backend)
    ledger = archive.verify_archive(
        path, expected_chain_id=anchor["chain_id"], expected_tip=anchor["block_id"], crypto=backend,
        observe_state=_observes_history(witness_keys, previous, anchor),
    )
    if ledger.height != anchor["height"]:
        raise HistoryError("archive does not end at the independently witnessed height")
    return ledger, anchor


def custody_snapshot(ledger, anchor):
    return {"schema": SNAPSHOT, "anchor": anchor, "state": ledger.state}


def verify_snapshot(snapshot, policy, expected_digest, bundle, *, at_unix, minimum_height=0,
                    previous=None, backend=None):
    """Authenticate external custody data against the current witness-signed state root."""
    anchor, witness_keys = authenticate(policy, expected_digest, bundle, at_unix=at_unix,
                                        minimum_height=minimum_height, previous=previous, backend=backend)
    if previous is not None and previous["height"] != anchor["height"]:
        raise HistoryError("replay the archive to establish continuity from the retained checkpoint")
    _fields(snapshot, ("schema", "anchor", "state"), "custody snapshot")
    if snapshot["schema"] != SNAPSHOT or codec.canonical(snapshot["anchor"]) != codec.canonical(anchor):
        raise HistoryError("snapshot is for another witnessed checkpoint")
    state = snapshot["state"]
    if type(state) is not dict or codec.digest("state", state) != anchor["state_root"]:
        raise HistoryError("snapshot data does not match the witnessed state root")
    _check_no_role_overlap(state, witness_keys)
    return {"verified": True, "anchor": anchor, "accounts": len(state["accounts"]),
            "archive_replayed": False, "assurance": "independently witnessed state commitment"}


def create_statement(path, policy, expected_digest, *, expected_tip, issued_at, valid_until,
                     backend=None):
    """Prepare exactly the archive named by the end user through a separate channel."""
    backend = backend if backend is not None else crypto.OpenSSLCrypto()
    witness_keys = validate_policy(policy, expected_digest, backend)
    _commitment(expected_tip, "signing operator's trusted archive tip")
    ledger = archive.verify_archive(
        path, expected_chain_id=policy["chain_id"], expected_tip=expected_tip, crypto=backend,
        observe_state=_observes_history(witness_keys),
    )
    result = {"schema": STATEMENT, "chain_id": ledger.chain_id, "policy_digest": expected_digest,
              "policy_version": policy["version"], "height": ledger.height, "block_id": ledger.tip,
              "state_root": ledger.state_commitment(), "issued_at": issued_at,
              "valid_until": valid_until}
    validate_statement(result, policy, expected_digest, at_unix=issued_at, minimum_height=0)
    return result


def _sign(name, keys, statement, policy, backend):
    configuration = policy["witnesses"].get(name)
    if configuration is None:
        raise HistoryError("unknown checkpoint witness")
    signatures = wallet.sign_message(backend, keys, checkpoint_message(statement), policy=configuration)
    if len(signatures) < configuration["threshold"]:
        raise HistoryError("wallet lacks the pinned keys for this witness")
    return {"schema": FRAGMENT, "witness": name, "statement": statement, "signatures": signatures}


def assemble(fragments):
    if not fragments:
        raise HistoryError("no checkpoint approval fragments supplied")
    statement = None
    approvals = {}
    for fragment in fragments:
        _fields(fragment, ("schema", "witness", "statement", "signatures"), "witness approval fragment")
        witness = fragment["witness"]
        if fragment["schema"] != FRAGMENT or type(witness) is not str or witness in approvals:
            raise HistoryError("invalid or duplicate checkpoint witness approval")
        if statement is None:
            statement = fragment["statement"]
        elif codec.canonical(fragment["statement"]) != codec.canonical(statement):
            raise HistoryError("witnesses signed different checkpoint statements")
        approvals[witness] = fragment["signatures"]
    return {"schema": BUNDLE, "statement": statement, "approvals": approvals}


def demo(path, destination, *, at_unix=None):
    """Generate nonpersistent witness keys for an isolated reference demonstration."""
    backend = crypto.OpenSSLCrypto()
    candidate = archive.verify_archive(path, crypto=backend)
    now = int(time.time()) if at_unix is None else at_unix
    keysets = {name: wallet.new_keys(backend) for name in ("witness-1", "witness-2", "witness-3")}
    policy = {"schema": POLICY, "chain_id": candidate.chain_id, "version": 1, "witness_threshold": 2,
              "minimum_height": 1, "maximum_age_seconds": 3600, "witnesses": {
                  name: {"threshold": 2, "keys": {algorithm: key.public_key for algorithm, key in keys.items()}}
                  for name, keys in keysets.items()
              }}
    pinned = policy_digest(policy)
    statement = create_statement(path, policy, pinned, expected_tip=candidate.tip,
                                 issued_at=now, valid_until=now + 3600, backend=backend)
    bundle = assemble([_sign(name, keys, statement, policy, backend)
                       for name, keys in tuple(keysets.items())[:2]])
    checked, anchor = verify_history(path, policy, pinned, bundle, at_unix=now, backend=backend)
    snapshot = custody_snapshot(checked, anchor)
    external = verify_snapshot(snapshot, policy, pinned, bundle, at_unix=now, backend=backend)
    destination.mkdir(mode=0o700, parents=True, exist_ok=False)
    for name, value in (("policy.json", policy), ("checkpoint.json", bundle), ("anchor.json", anchor),
                        ("custody-snapshot.json", snapshot), ("external-verification.json", external)):
        wallet.write_json(destination / name, value)
    (destination / "demo-policy-digest.txt").write_text(pinned + "\n", encoding="ascii")
    report = {"status": "passed", "anchor": anchor, "witnesses_validated": len(bundle["approvals"]),
              "snapshot": external, "assurance": "locally generated isolated demonstration keys"}
    wallet.write_json(destination / "report.json", report)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name, source in (("verify", "archive"), ("verify-snapshot", "snapshot")):
        command = commands.add_parser(name)
        command.add_argument(source, type=Path)
        command.add_argument("--checkpoint", type=Path, required=True)
        command.add_argument("--previous", type=Path, help="locally retained trusted anchor")
        command.add_argument("--minimum-height", type=int, default=0)
        if name == "verify":
            command.add_argument("--snapshot-out", type=Path)
            command.add_argument("--anchor-out", type=Path)
        command.add_argument("--policy", type=Path, required=True)
        command.add_argument("--policy-digest", required=True, help="independently trusted policy digest")
        command.add_argument("--at-unix", type=int, help="trusted verification time")
    sign = commands.add_parser("sign", help="create one witness approval after replaying a pinned archive")
    sign.add_argument("archive", type=Path)
    sign.add_argument("--expected-tip", required=True, help="terminal tip trusted by this witness")
    sign.add_argument("--policy", type=Path, required=True)
    sign.add_argument("--policy-digest", required=True)
    sign.add_argument("--witness", required=True)
    sign.add_argument("--wallet", type=Path, required=True)
    sign.add_argument("--issued-at", type=int, required=True)
    sign.add_argument("--valid-until", type=int, required=True)
    sign.add_argument("--output", type=Path, required=True)
    join = commands.add_parser("assemble")
    join.add_argument("fragments", nargs="+", type=Path)
    join.add_argument("--output", type=Path, required=True)
    show = commands.add_parser("policy-digest", help="compute a commitment for independent distribution")
    show.add_argument("policy", type=Path)
    init = commands.add_parser("witness-init", help="generate a separate local witness wallet and public record")
    init.add_argument("--witness", required=True)
    init.add_argument("--wallet", type=Path, required=True)
    init.add_argument("--public-output", type=Path, required=True)
    propose = commands.add_parser("policy-create", help="assemble a witness policy from public records only")
    propose.add_argument("--chain-id", required=True)
    propose.add_argument("--version", type=int, required=True)
    propose.add_argument("--quorum", type=int, required=True)
    propose.add_argument("--minimum-height", type=int, required=True)
    propose.add_argument("--maximum-age-seconds", type=int, required=True)
    propose.add_argument("--public-witness", action="append", type=Path, required=True)
    propose.add_argument("--output", type=Path, required=True)
    fixture = commands.add_parser("demo", help="qualify using independent local demonstration keys")
    fixture.add_argument("archive", type=Path)
    fixture.add_argument("--output", type=Path, required=True)
    fixture.add_argument("--at-unix", type=int)
    args = parser.parse_args(argv)
    try:
        if args.command == "demo":
            result = demo(args.archive, args.output, at_unix=args.at_unix)
        elif args.command == "policy-digest":
            print(policy_digest(wallet.read_json(args.policy)))
            return 0
        elif args.command == "witness-init":
            if not _WITNESS.fullmatch(args.witness):
                raise HistoryError("invalid witness identity")
            keys = wallet.new_keys(crypto.OpenSSLCrypto())
            wallet.save_wallet(args.wallet, keys)
            public = {algorithm: key.public_key for algorithm, key in keys.items()}
            wallet.write_json(args.public_output, {"witness": args.witness, "threshold": 2, "keys": public})
            result = {"witness": args.witness, "public_record_written": True}
        elif args.command == "policy-create":
            if not 2 <= len(args.public_witness) <= 8:
                raise HistoryError("witness policy requires two to eight public records")
            witnesses = {}
            for path in args.public_witness:
                entry = wallet.read_json(path)
                _fields(entry, ("witness", "threshold", "keys"), "public witness record")
                witness = entry["witness"]
                if type(witness) is not str or witness in witnesses:
                    raise HistoryError("invalid or duplicate public witness record")
                witnesses[witness] = {"threshold": entry["threshold"], "keys": entry["keys"]}
            policy = {"schema": POLICY, "chain_id": args.chain_id, "version": args.version,
                      "witness_threshold": args.quorum, "minimum_height": args.minimum_height,
                      "maximum_age_seconds": args.maximum_age_seconds, "witnesses": witnesses}
            pin = policy_digest(policy)
            validate_policy(policy, pin, crypto.OpenSSLCrypto())
            wallet.write_json(args.output, policy)
            result = {"policy_digest": pin, "version": args.version}
        elif args.command == "assemble":
            if len(args.fragments) > 8:
                raise HistoryError("checkpoint approval exceeds the supported witness count")
            bundle = assemble([wallet.read_json(fragment) for fragment in args.fragments])
            wallet.write_json(args.output, bundle)
            result = {"assembled_witnesses": len(bundle["approvals"])}
        elif args.command == "sign":
            backend = crypto.OpenSSLCrypto()
            policy = wallet.read_json(args.policy)
            statement = create_statement(args.archive, policy, args.policy_digest,
                                         expected_tip=args.expected_tip, issued_at=args.issued_at,
                                         valid_until=args.valid_until, backend=backend)
            if not args.issued_at <= int(time.time()) < args.valid_until:
                raise HistoryError("signing operator's current time is outside the witness issuance window")
            fragment = _sign(args.witness, wallet.load_wallet(args.wallet, backend), statement, policy, backend)
            wallet.write_json(args.output, fragment)
            result = {"witness": args.witness, "height": statement["height"]}
        else:
            now = int(time.time()) if args.at_unix is None else args.at_unix
            policy = wallet.read_json(args.policy)
            bundle = wallet.read_json(args.checkpoint)
            previous = wallet.read_json(args.previous) if args.previous else None
            constraints = {"at_unix": now, "minimum_height": args.minimum_height, "previous": previous}
            if args.command == "verify":
                ledger, anchor = verify_history(args.archive, policy, args.policy_digest, bundle, **constraints)
                if args.snapshot_out:
                    wallet.write_json(args.snapshot_out, custody_snapshot(ledger, anchor))
                if args.anchor_out:
                    wallet.write_json(args.anchor_out, anchor)
                result = {"verified": True, "anchor": anchor, "archive_replayed": True}
            else:
                result = verify_snapshot(wallet.read_json(args.snapshot), policy, args.policy_digest,
                                         bundle, **constraints)
        print(codec.canonical(result).decode("ascii"))
        return 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        parser.exit(2, f"checkpoint verification failed: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
