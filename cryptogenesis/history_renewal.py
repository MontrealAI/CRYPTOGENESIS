"""Protected bootstrap pins and jointly authorized witness-policy renewal."""

from __future__ import annotations

import argparse
from contextlib import contextmanager
import os
from pathlib import Path
import stat
import time

from . import archive, codec, crypto, history, wallet
from .ledger import block_id

TRUST = "cryptogenesis.history-trust.v1"
TRANSITION = "cryptogenesis.witness-renewal.v1"
APPROVAL = "cryptogenesis.witness-renewal-approval.v1"
RENEWAL = "cryptogenesis.witness-renewal-bundle.v1"
WITNESS_STATE = "cryptogenesis.witness-signing-state.v1"
SIDES = ("outgoing", "incoming")
STATE_NAME = "trust.json"
MAX_AUDIT_RECORDS = 512
MAX_AUDIT_BYTES = 32 * 1024 * 1024


def _private(info, kind):
    return kind(info.st_mode) and info.st_uid == os.geteuid() and not info.st_mode & 0o077


def _load_private(path):
    if not _private(path.lstat(), stat.S_ISREG):
        raise history.HistoryError("trust-state file must be private and owned by the operator")
    return wallet.read_json(path)


@contextmanager
def _state_lock(directory):
    import fcntl

    directory = Path(directory)
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not _private(directory.lstat(), stat.S_ISDIR):
        raise history.HistoryError("trust-state directory must be private and owned by the operator")
    flags = os.O_RDWR | os.O_CREAT | os.O_NONBLOCK | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(directory / ".history.lock", flags, 0o600)
    with os.fdopen(descriptor, "a+b") as lock:
        if not _private(os.fstat(lock.fileno()), stat.S_ISREG):
            raise history.HistoryError("trust-state lock must be a private regular file")
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield directory


def _read_state(path, backend):
    try:
        if not _private(path.parent.lstat(), stat.S_ISDIR):
            raise history.HistoryError("trust-state directory must be private and owned by the operator")
        record = _load_private(path)
    except FileNotFoundError as exc:
        raise history.HistoryError("no protected history bootstrap state is installed") from exc
    history._fields(record, ("schema", "policy", "anchor", "minimum_height", "last_verified_at", "valid_until",
                             "evidence_digest"),
                    "protected trust state")
    if record["schema"] != TRUST:
        raise history.HistoryError("unknown protected trust-state schema")
    anchor = record["anchor"]
    history._check_previous(anchor, anchor)
    policy = record["policy"]
    history.validate_policy(policy, anchor["policy_digest"], backend)
    if policy["chain_id"] != anchor["chain_id"] or policy["version"] != anchor["policy_version"]:
        raise history.HistoryError("retained policy and anchor disagree")
    minimum = history._integer(record["minimum_height"], 1, "retained minimum height")
    if anchor["height"] < max(minimum, policy["minimum_height"]):
        raise history.HistoryError("retained anchor is below the configured minimum")
    checked = history._integer(record["last_verified_at"], anchor["issued_at"], "retained verification time")
    expiry = history._integer(record["valid_until"], checked + 1, "retained expiration time")
    if expiry - anchor["issued_at"] > policy["maximum_age_seconds"]:
        raise history.HistoryError("retained expiration exceeds witness policy")
    history._commitment(record["evidence_digest"], "retained verification evidence digest")
    return record


def _record(policy, anchor, minimum_height, at_unix, valid_until, evidence):
    return {"schema": TRUST, "policy": policy, "anchor": anchor,
            "minimum_height": max(1, minimum_height, policy["minimum_height"]),
            "last_verified_at": at_unix, "valid_until": valid_until, "evidence_digest": evidence}


def _receipt(record, mode):
    return {"verified": True, "mode": mode, "anchor": record["anchor"],
            "minimum_height": record["minimum_height"], "verified_at": record["last_verified_at"],
            "valid_until": record["valid_until"], "evidence_digest": record["evidence_digest"]}


def _evidence(policy, checkpoint, renewal, verified_at, parent):
    return {"kind": "history-verification", "prior_evidence": parent, "policy": policy,
            "checkpoint": checkpoint, "renewal": renewal, "verified_at": verified_at}


def _save_evidence(directory, evidence):
    digest = codec.digest("history-verification-evidence", evidence)
    location = directory / "evidence"
    location.mkdir(mode=0o700, exist_ok=True)
    if not _private(location.lstat(), stat.S_ISDIR):
        raise history.HistoryError("verification evidence directory must be private")
    path = location / (digest.replace(":", "-") + ".json")
    if path.exists() or path.is_symlink():
        if _load_private(path) != evidence:
            raise history.HistoryError("retained verification evidence does not match its commitment")
    else:
        wallet.write_json(path, evidence)
    return digest


def retained_checkpoint(state_directory, *, at_unix=None):
    """Return a fresh, locally pinned block commitment, or stop before network use."""
    directory = Path(state_directory)
    backend = crypto.OpenSSLCrypto()
    record = _read_state(directory / STATE_NAME, backend)
    now = int(time.time()) if at_unix is None else at_unix
    history._integer(now, record["last_verified_at"], "verification time before retained trusted clock")
    if now >= record["valid_until"]:
        raise history.HistoryError("protected history checkpoint expired; advance from a fresh witness bundle")
    _verify_record_evidence(directory, record, now, backend)
    anchor = record["anchor"]
    return {"schema": 1, **{key: anchor[key] for key in ("chain_id", "height", "block_id")}}


def _read_evidence(directory, digest):
    location = directory / "evidence"
    try:
        if not _private(location.lstat(), stat.S_ISDIR):
            raise history.HistoryError("verification evidence directory must be private")
        evidence = _load_private(location / (digest.replace(":", "-") + ".json"))
    except FileNotFoundError as exc:
        raise history.HistoryError("protected history checkpoint evidence is missing") from exc
    history._fields(evidence, ("kind", "prior_evidence", "policy", "checkpoint", "renewal", "verified_at"),
                    "verification evidence")
    if (evidence["kind"] != "history-verification"
            or codec.digest("history-verification-evidence", evidence) != digest):
        raise history.HistoryError("verification evidence differs from its retained digest")
    return evidence


def _verify_record_evidence(directory, record, at_unix, backend):
    evidence = _read_evidence(directory, record["evidence_digest"])
    _verify_evidence(record, evidence, at_unix, backend)


def _verify_evidence(record, evidence, at_unix, backend):
    anchor = record["anchor"]
    checked, _ = history.authenticate(record["policy"], anchor["policy_digest"], evidence["checkpoint"],
                                      at_unix=at_unix, minimum_height=record["minimum_height"], backend=backend)
    if (checked != anchor or evidence["policy"] != record["policy"]
            or evidence["verified_at"] != record["last_verified_at"]
            or evidence["checkpoint"]["statement"]["valid_until"] != record["valid_until"]):
        raise history.HistoryError("retained anchor differs from its verified evidence")


def audit(state_directory, archive_path, initial_digest, *, required_anchors=(), independent_keys=(), snapshot=None):
    """Replay retained handovers and any independently authenticated ancestry requirements."""
    directory = Path(state_directory)
    backend = crypto.OpenSSLCrypto()
    current = _read_state(directory / STATE_NAME, backend)
    return _audit(directory, archive_path, initial_digest, current, backend,
                  required_anchors=required_anchors, independent_keys=independent_keys, snapshot=snapshot)


def _audit(directory, archive_path, initial_digest, current, backend, *, required_anchors=(),
           independent_keys=(), pending=None, snapshot=None):
    history._commitment(initial_digest, "independently trusted initial policy digest")
    if pending is not None and codec.digest("history-verification-evidence", pending) != current["evidence_digest"]:
        raise history.HistoryError("proposed evidence does not match the proposed trust state")
    records = []
    total_bytes = 0
    cursor = current["evidence_digest"]
    while cursor is not None:
        if len(records) == MAX_AUDIT_RECORDS:
            raise history.HistoryError("protected witness audit record limit exceeded")
        history._commitment(cursor, "historical verification evidence digest")
        record = pending if pending is not None and not records else _read_evidence(directory, cursor)
        total_bytes += len(codec.canonical(record))
        if total_bytes > MAX_AUDIT_BYTES:
            raise history.HistoryError("protected witness audit byte limit exceeded")
        records.append(record)
        cursor = record["prior_evidence"]

    anchors, all_keys = [], set()
    previous, old, old_digest, last_checked = None, None, initial_digest, 0
    for record in reversed(records):
        policy, checkpoint = record["policy"], record["checkpoint"]
        checked = history._integer(record["verified_at"], last_checked, "historical verification time")
        pin = old_digest
        if record["renewal"] is not None:
            if previous is None:
                raise history.HistoryError("initial trust evidence cannot renew a prior policy")
            history._fields(checkpoint, ("schema", "statement", "approvals"), "checkpoint bundle")
            transition = renewal_statement(previous, checkpoint["statement"])
            pin, _ = _check_renewal(record["renewal"], transition, old, old_digest, policy, checked, backend)
        previous, keys = history.authenticate(policy, pin, checkpoint, at_unix=checked,
                                               previous=previous, backend=backend)
        anchors.append(previous)
        all_keys.update(keys)
        old, old_digest, last_checked = policy, pin, checked
    _verify_evidence(current, records[0], current["last_verified_at"], backend)
    if previous != current["anchor"]:
        raise history.HistoryError("audited history does not reach the protected trust anchor")
    positions = {anchor["height"]: (anchor["block_id"], anchor["state_root"]) for anchor in anchors}
    for required in required_anchors:
        history._check_previous(previous, required)
        identity = (required["block_id"], required["state_root"])
        if positions.setdefault(required["height"], identity) != identity:
            raise history.HistoryError("independent pin conflicts with an audited checkpoint")
        anchors.append(required)
    independent_keys = set(independent_keys)
    if independent_keys.intersection(all_keys):
        raise history.HistoryError("a pin custodian key is reused by a checkpoint witness")
    ledger = archive.verify_archive(
        archive_path, expected_chain_id=previous["chain_id"], expected_tip=previous["block_id"],
        crypto=backend, observe_state=history._observes_history(all_keys | independent_keys, *anchors),
        **({"snapshot": snapshot} if snapshot is not None else {}),
    )
    if ledger.height != previous["height"]:
        raise history.HistoryError("audited archive does not end at the protected trust height")
    return {"verified": True, "retained_records": len(records), "anchor": previous,
            "freshness_checked_at_recorded_verification_times": True}


def bootstrap(state_directory, archive_path, policy, pinned_digest, checkpoint, *, at_unix,
              minimum_height=1):
    """Independently provision a first pin and atomically record verified history."""
    with _state_lock(state_directory) as directory:
        destination = directory / STATE_NAME
        if destination.exists() or destination.is_symlink():
            raise history.HistoryError("a protected bootstrap anchor already exists")
        _, anchor = history.verify_history(archive_path, policy, pinned_digest, checkpoint,
                                           at_unix=at_unix, minimum_height=minimum_height)
        evidence = _save_evidence(directory, _evidence(policy, checkpoint, None, at_unix, None))
        record = _record(policy, anchor, minimum_height, at_unix,
                         checkpoint["statement"]["valid_until"], evidence)
        wallet.write_json(destination, record)
    return _receipt(record, "bootstrap")


def _credentials(policy):
    return {key: witness for witness, configuration in policy["witnesses"].items()
            for key in configuration["keys"].values()}


def renewal_message(transition, side):
    if side not in SIDES:
        raise history.HistoryError("invalid witness renewal role")
    return b"CRYPTOGENESIS/witness-renewal/v1\x00" + side.encode("ascii") + b"\x00" + codec.canonical(transition)


def renewal_statement(previous, checkpoint_statement):
    """Bind a policy handover to exactly one previously accepted anchor and new head."""
    return {"schema": TRANSITION, "previous": previous, "checkpoint": checkpoint_statement}


def _renewal_policies(transition, old, old_digest, new, at_unix, backend):
    history._fields(transition, ("schema", "previous", "checkpoint"), "witness renewal statement")
    if transition["schema"] != TRANSITION:
        raise history.HistoryError("unknown witness renewal statement schema")
    previous = transition["previous"]
    history._check_previous(previous, previous)
    history.validate_policy(old, old_digest, backend)
    if (previous["policy_digest"] != old_digest or previous["policy_version"] != old["version"]
            or previous["height"] < old["minimum_height"] or previous["chain_id"] != old["chain_id"]):
        raise history.HistoryError("approved predecessor does not match the old witness policy")

    new_digest = history.policy_digest(new)
    history.validate_policy(new, new_digest, backend)
    if new["version"] != old["version"] + 1 or new["chain_id"] != old["chain_id"]:
        raise history.HistoryError("witness renewal must advance one version on the same chain")
    if new["minimum_height"] < old["minimum_height"] or new["maximum_age_seconds"] > old["maximum_age_seconds"]:
        raise history.HistoryError("witness renewal weakens bootstrap height or freshness requirements")

    former, successor = _credentials(old), _credentials(new)
    if any(former[key] != successor[key] for key in former.keys() & successor.keys()):
        raise history.HistoryError("a retained witness key cannot be assigned to a different identity")

    statement = transition["checkpoint"]
    history.validate_statement(statement, new, new_digest, at_unix=at_unix,
                               minimum_height=previous["height"])
    history._check_previous(history.retained_anchor(statement), previous)
    return new_digest, set(former) | set(successor)


def _check_renewal(renewal, transition, old, old_digest, new, at_unix, backend):
    history._fields(renewal, ("schema", "transition", *SIDES), "witness renewal bundle")
    if renewal["schema"] != RENEWAL or renewal["transition"] != transition:
        raise history.HistoryError("renewal bundle does not match the retained predecessor and new checkpoint")
    digest, keys = _renewal_policies(transition, old, old_digest, new, at_unix, backend)
    for side, policy in zip(SIDES, (old, new)):
        history.verify_approvals(policy, renewal[side], renewal_message(transition, side), backend)
    return digest, keys


def _replay(archive_path, anchor, previous, keys, backend):
    ledger = archive.verify_archive(
        archive_path, expected_chain_id=anchor["chain_id"], expected_tip=anchor["block_id"],
        crypto=backend, observe_state=history._observes_history(keys, previous, anchor),
    )
    if ledger.height != anchor["height"]:
        raise history.HistoryError("archive does not end at the independently verified checkpoint height")
    return ledger


def advance(state_directory, archive_path, checkpoint, *, at_unix, new_policy=None, renewal=None,
            minimum_height=None):
    """Verify ascent or a two-sided handover, then replace protected state atomically."""
    backend = crypto.OpenSSLCrypto()
    with _state_lock(state_directory) as directory:
        record, evidence, mode, previous, keys = _prepare_advance(
            directory, checkpoint, backend, at_unix=at_unix, new_policy=new_policy,
            renewal=renewal, minimum_height=minimum_height,
        )
        _replay(archive_path, record["anchor"], previous, keys, backend)
        _save_evidence(directory, evidence)
        wallet.write_json(directory / STATE_NAME, record, replace=True)
    return _receipt(record, mode)


def _prepare_advance(directory, checkpoint, backend, *, at_unix, new_policy, renewal, minimum_height):
    """Build a proposed record under the state lock without publishing it."""
    current = _read_state(directory / STATE_NAME, backend)
    old, previous = current["policy"], current["anchor"]
    history._integer(at_unix, current["last_verified_at"], "verification time before retained trusted clock")
    _verify_record_evidence(directory, current, current["last_verified_at"], backend)
    minimum = current["minimum_height"]
    if minimum_height is not None:
        minimum = history._integer(minimum_height, minimum, "minimum height below retained floor")
    if (new_policy is None) != (renewal is None):
        raise history.HistoryError("a new policy and its jointly approved renewal are both required")
    if new_policy is None:
        policy, pin = old, previous["policy_digest"]
        added_keys = set()
        mode = "same-policy"
    else:
        policy = new_policy
        history._fields(checkpoint, ("schema", "statement", "approvals"), "checkpoint bundle")
        transition = renewal_statement(previous, checkpoint["statement"])
        pin, added_keys = _check_renewal(renewal, transition, old, previous["policy_digest"],
                                        policy, at_unix, backend)
        mode = "renewed-policy"
    anchor, witness_keys = history.authenticate(policy, pin, checkpoint, at_unix=at_unix,
                                                minimum_height=minimum, previous=previous, backend=backend)
    evidence = _evidence(policy, checkpoint, renewal, at_unix, current["evidence_digest"])
    digest = codec.digest("history-verification-evidence", evidence)
    record = _record(policy, anchor, minimum, at_unix, checkpoint["statement"]["valid_until"], digest)
    return record, evidence, mode, previous, witness_keys | added_keys


def _make_approval(transition, side, witness, keyset, policy, backend):
    if type(witness) is not str or witness not in policy["witnesses"]:
        raise history.HistoryError("unknown renewal witness")
    configuration = policy["witnesses"][witness]
    signatures = wallet.sign_message(backend, keyset, renewal_message(transition, side), policy=configuration)
    if len(signatures) < configuration["threshold"]:
        raise history.HistoryError("wallet lacks the required approved witness credentials")
    return {"schema": APPROVAL, "transition": transition, "side": side,
            "witness": witness, "signatures": signatures}


def approve(state_directory, archive_path, transition, old, pinned_old_digest, new, *, side,
            witness, keyset, at_unix, backend=None):
    """Issue a detached approval once per witness role and outgoing policy."""
    if side not in SIDES:
        raise history.HistoryError("invalid witness renewal role")
    backend = backend if backend is not None else crypto.OpenSSLCrypto()
    _, keys = _renewal_policies(transition, old, pinned_old_digest, new, at_unix, backend)
    anchor = history.retained_anchor(transition["checkpoint"])
    previous = transition["previous"]
    intent = codec.digest("witness-renewal-approval-slot", {
        "chain_id": old["chain_id"], "old_policy_version": old["version"],
        "old_policy_digest": pinned_old_digest, "side": side, "witness": witness,
    })
    with _state_lock(state_directory) as directory:
        path = directory / (intent.replace(":", "-") + ".json")
        if path.exists() or path.is_symlink():
            record = _load_private(path)
            history._fields(record, ("schema", "approval", "last_verified_at"), "local witness signing state")
            if record["schema"] != WITNESS_STATE:
                raise history.HistoryError("unknown local witness signing-state schema")
            result = record["approval"]
            history._fields(result, ("schema", "transition", "side", "witness", "signatures"),
                            "retained witness approval")
            if (result["schema"] != APPROVAL or result["side"] != side or result["witness"] != witness
                    or _handover_identity(result["transition"]) != _handover_identity(transition)):
                raise history.HistoryError("witness already approved a different policy successor")
            history._integer(at_unix, record["last_verified_at"], "witness clock before last approval")
            if result["transition"] == transition:
                return result
            if transition["checkpoint"]["issued_at"] <= result["transition"]["checkpoint"]["issued_at"]:
                raise history.HistoryError("renewal reissuance must advance its checkpoint issuance time")
        _replay(archive_path, anchor, previous, keys, backend)
        policy = old if side == "outgoing" else new
        result = _make_approval(transition, side, witness, keyset, policy, backend)
        wallet.write_json(path, {"schema": WITNESS_STATE, "approval": result,
                                 "last_verified_at": at_unix}, replace=path.exists())
    return result


def _handover_identity(transition):
    """Keep the successor and both history commitments locked across reissuance."""
    return transition | {"checkpoint": {key: value for key, value in transition["checkpoint"].items()
                                        if key not in {"issued_at", "valid_until"}}}


def assemble(approvals):
    if type(approvals) is not list or not 2 <= len(approvals) <= 16:
        raise history.HistoryError("renewal requires two to sixteen approvals")
    bundles = {side: {} for side in SIDES}
    transition = None
    for approval in approvals:
        history._fields(approval, ("schema", "transition", "side", "witness", "signatures"),
                        "detached witness renewal approval")
        side, witness = approval["side"], approval["witness"]
        if approval["schema"] != APPROVAL or side not in SIDES or type(witness) is not str:
            raise history.HistoryError("invalid witness renewal approval")
        if transition is None:
            transition = approval["transition"]
        if approval["transition"] != transition or witness in bundles[side]:
            raise history.HistoryError("renewal fragments disagree or repeat a witness role")
        bundles[side][witness] = approval["signatures"]
    if not all(bundles.values()):
        raise history.HistoryError("renewal requires outgoing and incoming approvals")
    return {"schema": RENEWAL, "transition": transition, **bundles}


def _fixture_policy(chain, version, algorithms, backend):
    keys = {f"witness-{version}-{number}": wallet.new_keys(backend, algorithms)
            for number in (1, 2, 3)}
    policy = {"schema": history.POLICY, "chain_id": chain, "version": version,
              "witness_threshold": 2, "minimum_height": 1, "maximum_age_seconds": 3600,
              "witnesses": {name: {"threshold": 2, "keys": {algorithm: key.public_key
                                                           for algorithm, key in keyset.items()}}
                            for name, keyset in keys.items()}}
    return policy, keys


def demo(archive_path, output, *, at_unix=None):
    """Rehearse local signatures, policy migration, and protected pin advancement."""
    backend = crypto.OpenSSLCrypto()
    initial_blocks = []

    def keep_first_block(ledger, block):
        if ledger.height == 1:
            initial_blocks.append(block)

    chain = archive.verify_archive(archive_path, crypto=backend, observe_state=keep_first_block)
    if not initial_blocks:
        raise history.HistoryError("witness renewal demonstration requires a certified block")
    now = int(time.time()) if at_unix is None else at_unix
    history._integer(now, 1, "demonstration clock")
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    state = output / "protected"
    predecessor = output / "predecessor-archive.jsonl"
    archive.write_archive(predecessor, chain.genesis, initial_blocks)
    old_tip = block_id(initial_blocks[0]["body"])
    policies = [_fixture_policy(chain.chain_id, version, algorithms, backend)
                for version, algorithms in enumerate((crypto.DEFAULT_ALGORITHMS[:2],
                                                      crypto.DEFAULT_ALGORITHMS[1:]), 1)]
    checkpoints = []
    for (policy, keys), path, tip in zip(policies, (predecessor, archive_path), (old_tip, chain.tip)):
        issued = now - 1 if policy["version"] == 1 else now
        statement = history.create_statement(path, policy, history.policy_digest(policy),
                                             expected_tip=tip, issued_at=issued,
                                             valid_until=issued + 3600, backend=backend)
        checkpoint = history.assemble([history._sign(name, keyset, statement, policy, backend)
                                       for name, keyset in tuple(keys.items())[:policy["witness_threshold"]]])
        checkpoints.append(checkpoint)
        wallet.write_json(output / f"policy-{policy['version']}.json", policy)
        wallet.write_json(output / f"checkpoint-{policy['version']}.json", checkpoint)
    old, old_keys = policies[0]
    new, new_keys = policies[1]
    initial = bootstrap(state, predecessor, old, history.policy_digest(old), checkpoints[0], at_unix=now)
    transition = renewal_statement(initial["anchor"], checkpoints[1]["statement"])
    approvals = [approve(output / f"local-witness-{name}", archive_path, transition, old,
                         history.policy_digest(old), new, side=side, witness=name, keyset=keyset,
                         at_unix=now, backend=backend)
                 for side, keysets in zip(SIDES, (old_keys, new_keys))
                 for name, keyset in tuple(keysets.items())[:2]]
    renewal = assemble(approvals)
    result = advance(state, archive_path, checkpoints[1], at_unix=now, new_policy=new, renewal=renewal)
    wallet.write_json(output / "renewal.json", renewal)
    receipt = {"bootstrap": initial, "renewal": result, "certified_height": chain.height,
               "archive_tip": chain.tip, "outgoing_witnesses": len(renewal["outgoing"]),
               "incoming_witnesses": len(renewal["incoming"]), "separate_operator_hosts": False}
    receipt["audit"] = audit(state, archive_path, history.policy_digest(old))
    wallet.write_json(output / "report.json", receipt)
    return receipt


def _commands():
    root = argparse.ArgumentParser(description=__doc__)
    commands = root.add_subparsers(dest="command", required=True)
    for name in ("bootstrap", "advance"):
        sub = commands.add_parser(name)
        sub.add_argument("archive", type=Path)
        sub.add_argument("--state", type=Path, required=True)
        sub.add_argument("--checkpoint", type=Path, required=True)
        sub.add_argument("--policy", type=Path, required=name == "bootstrap")
        sub.add_argument("--minimum-height", type=int)
        if name == "bootstrap":
            sub.add_argument("--policy-digest", required=True)
        else:
            sub.add_argument("--renewal", type=Path)
    prepare = commands.add_parser("prepare", help="bind a proposed handover to a previously verified anchor")
    previous = prepare.add_mutually_exclusive_group(required=True)
    previous.add_argument("--state", type=Path, help="protected operator trust directory")
    previous.add_argument("--previous", type=Path, help="independently retained anchor document")
    prepare.add_argument("--checkpoint", type=Path, required=True)
    prepare.add_argument("--output", type=Path, required=True)
    sign = commands.add_parser("approve", help="sign one side of a reviewed witness handover")
    sign.add_argument("archive", type=Path)
    sign.add_argument("--state", type=Path, required=True, help="private persistent witness state directory")
    sign.add_argument("--transition", type=Path, required=True)
    sign.add_argument("--reviewed-transition", required=True, help="independently reviewed transition digest")
    sign.add_argument("--old-policy", type=Path, required=True)
    sign.add_argument("--old-policy-digest", required=True, help="independently verified predecessor pin")
    sign.add_argument("--new-policy", type=Path, required=True)
    sign.add_argument("--side", choices=SIDES, required=True)
    sign.add_argument("--witness", required=True)
    sign.add_argument("--wallet", type=Path, required=True)
    sign.add_argument("--output", type=Path, required=True)
    join = commands.add_parser("assemble")
    join.add_argument("--approval", type=Path, action="append", required=True)
    join.add_argument("--output", type=Path, required=True)
    status = commands.add_parser("status", help="read the local pin and show its freshness")
    status.add_argument("--state", type=Path, required=True)
    check = commands.add_parser("audit", help="replay the public archive and retained witness handovers")
    check.add_argument("archive", type=Path)
    check.add_argument("--state", type=Path, required=True)
    check.add_argument("--initial-policy-digest", required=True)
    check.add_argument("--snapshot", nargs=3, metavar=("SHA256", "BYTES", "HEIGHT"))
    fixture = commands.add_parser("demo")
    fixture.add_argument("archive", type=Path)
    fixture.add_argument("--output", type=Path, required=True)
    return root


def main(argv=None):
    parser = _commands()
    args = parser.parse_args(argv)
    now = int(time.time())
    try:
        if args.command == "bootstrap":
            result = bootstrap(args.state, args.archive, wallet.read_json(args.policy), args.policy_digest,
                               wallet.read_json(args.checkpoint), at_unix=now,
                               minimum_height=1 if args.minimum_height is None else args.minimum_height)
        elif args.command == "advance":
            new = None if args.policy is None else wallet.read_json(args.policy)
            renewal = None if args.renewal is None else wallet.read_json(args.renewal)
            result = advance(args.state, args.archive, wallet.read_json(args.checkpoint),
                             at_unix=now, minimum_height=args.minimum_height, new_policy=new, renewal=renewal)
        elif args.command == "prepare":
            if args.state is None:
                previous = wallet.read_json(args.previous)
            else:
                previous = _read_state(args.state / STATE_NAME, crypto.OpenSSLCrypto())["anchor"]
            checkpoint = wallet.read_json(args.checkpoint)
            transition = renewal_statement(previous, checkpoint["statement"])
            wallet.write_json(args.output, transition)
            result = {"transition_digest": codec.digest("reviewed-witness-renewal", transition)}
        elif args.command == "approve":
            transition = wallet.read_json(args.transition)
            digest = codec.digest("reviewed-witness-renewal", transition)
            if args.reviewed_transition != digest:
                raise history.HistoryError("renewal differs from the independently reviewed request")
            backend = crypto.OpenSSLCrypto()
            proof = approve(args.state, args.archive, transition, wallet.read_json(args.old_policy),
                            args.old_policy_digest, wallet.read_json(args.new_policy), side=args.side,
                            witness=args.witness, keyset=wallet.load_wallet(args.wallet, backend),
                            at_unix=now, backend=backend)
            wallet.write_json(args.output, proof)
            result = {"side": args.side, "witness": args.witness, "transition_digest": digest}
        elif args.command == "assemble":
            if len(args.approval) > 16:
                raise history.HistoryError("renewal exceeds the maximum number of approvals")
            renewal = assemble([wallet.read_json(path) for path in args.approval])
            wallet.write_json(args.output, renewal)
            result = {side: len(renewal[side]) for side in SIDES}
        elif args.command == "status":
            backend = crypto.OpenSSLCrypto()
            record = _read_state(args.state / STATE_NAME, backend)
            _verify_record_evidence(args.state, record, record["last_verified_at"], backend)
            result = _receipt(record, "retained") | {
                "fresh": record["last_verified_at"] <= now < record["valid_until"],
            }
        elif args.command == "audit":
            result = audit(args.state, args.archive, args.initial_policy_digest,
                           snapshot=archive.ArchivePin.parse(args.snapshot) if args.snapshot else None)
        else:
            result = demo(args.archive, args.output, at_unix=now)
        print(codec.canonical(result).decode("ascii"))
        return 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        parser.exit(2, f"history renewal failed: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
