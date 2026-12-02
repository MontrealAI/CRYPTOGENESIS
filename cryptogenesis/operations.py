"""Explicit local operator actions. No background key use or AI execution."""

from pathlib import Path

from .crypto import SUPPORTED_ALGORITHMS
from .ledger import RESEARCH_RESERVE_ALGORITHM, envelope, make_policy, proof_message, tx_message
from .network import Coordinator
from .node import NodeError
from .wallet import load_wallet, new_keys, read_json, save_wallet, sign_message, write_json


def _wallet_path(directory, identity, version=None):
    # Identity values must already come from the verified ledger. Keep an
    # additional filesystem boundary here because identifiers enter filenames.
    if (type(identity) is not str or not identity or identity in (".", "..")
            or any(char not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.:-" for char in identity)):
        raise NodeError("invalid wallet identity")
    suffix = "" if version is None else f".v{version}"
    return Path(directory) / "wallets" / f"{identity}{suffix}.wallet.json"


def _keys_for_policy(directory, identity, policy, crypto, *, retired=()):
    """Find a durable wallet containing the eligible policy threshold."""
    active = {name: public for name, public in policy["keys"].items()
              if SUPPORTED_ALGORITHMS[name].family not in retired}
    for path in (_wallet_path(directory, identity, policy["version"]), _wallet_path(directory, identity)):
        if not path.exists():
            continue
        keys = load_wallet(path, crypto)
        matches = {name: key for name, key in keys.items() if active.get(name) == key.public_key}
        if len(matches) >= policy["threshold"]:
            return matches
    raise NodeError("no durable wallet matches the account's verified current policy")


def _activate_rotations(directory, coordinator, result):
    activated = []
    if not result["committed_nodes"]:
        result["activated_wallets"] = activated
        return result
    ledger, _ = coordinator.snapshot()
    for item in result["block"]["body"]["transactions"]:
        body = item["body"]
        if body["kind"] not in {"rotate", "rotate_validator"}:
            continue
        proposed = body["payload"]["policy"]
        if body["kind"] == "rotate_validator":
            identity = body["payload"]["validator"]
            if identity not in result["committed_nodes"]:
                continue
            current = ledger.state["validators"].get(identity)
        else:
            identity = body["actor"]
            current = ledger.state["accounts"].get(identity, {}).get("policy")
        if current != proposed:
            # An old recovery artifact must never roll back a newer wallet.
            continue
        candidate = _wallet_path(directory, identity, proposed["version"])
        if body["kind"] == "rotate_validator" and not candidate.exists():
            # A separately operated validator may hold its replacement keys.
            continue
        keys = load_wallet(candidate, coordinator.crypto)
        if {algorithm: key.public_key for algorithm, key in keys.items()} != proposed["keys"]:
            raise NodeError("replacement wallet does not match the verified current policy")
        save_wallet(_wallet_path(directory, identity), keys, replace=True)
        activated.append(identity)
    result["activated_wallets"] = activated
    return result


def transfer(directory: Path, sender: str, recipient: str, amount: int):
    coordinator = Coordinator(directory)
    ledger, _ = coordinator.snapshot()
    body = ledger.transaction("transfer", sender, {"to": recipient, "amount": amount})
    if sender not in ledger.state["accounts"]:
        raise NodeError("sender is not registered")
    if recipient not in ledger.state["accounts"] or type(amount) is not int or amount <= 0:
        raise NodeError("recipient must be registered and amount must be a positive integer")
    retired = ledger.state["retired_families"]
    keys = _keys_for_policy(directory, sender, ledger.state["accounts"][sender]["policy"], coordinator.crypto,
                            retired=retired)
    transaction = envelope(body, sign_message(coordinator.crypto, keys, tx_message(body),
                           retired=retired, policy=ledger.state["accounts"][sender]["policy"]))
    return coordinator.submit(transaction)


def _governance_approvals(directory, coordinator, ledger, body, retired):
    approvals = {}
    for validator, policy in ledger.state["validators"].items():
        try:
            keys = _keys_for_policy(directory, validator, policy, coordinator.crypto, retired=retired)
            signatures = sign_message(coordinator.crypto, keys, tx_message(body), retired=retired, policy=policy)
            if len({SUPPORTED_ALGORITHMS[algorithm].family for algorithm in signatures}) >= policy["threshold"]:
                approvals[validator] = signatures
        except (OSError, ValueError):
            continue
    if len(approvals) < ledger.quorum:
        raise NodeError(f"governance requires {ledger.quorum} validators with usable authorized keys")
    return approvals


def retire(directory: Path, family: str):
    coordinator = Coordinator(directory)
    ledger, _ = coordinator.snapshot()
    body = ledger.transaction("retire_family", "governance", {"family": family})
    retired = ledger.governance_retired_families(family)
    if "research_reserve" in ledger.genesis:
        return _submit_research_governance(directory, coordinator, ledger, body, retired)
    approvals = _governance_approvals(directory, coordinator, ledger, body, retired)
    return coordinator.submit(envelope(body, approvals=approvals))


def _submit_research_governance(directory, coordinator, ledger, body, retired, proof=None):
    pending = Path(directory) / "pending" / f"governance-{body['nonce']}.json"
    if pending.exists():
        saved = read_json(pending)["body"]
        scope = ("kind", "actor", "chain_id", "nonce", "policy_version", "payload")
        if any(saved.get(key) != body[key] for key in scope):
            raise NodeError("another governance action is pending at this nonce")
        return coordinator.resume(pending)
    approvals = _governance_approvals(directory, coordinator, ledger, body, retired)
    transaction = envelope(body, proof=proof, approvals=approvals)
    ledger.prepare_block([transaction])
    write_json(pending, transaction)
    return coordinator.submit(transaction)


def admit_reserve(directory: Path, algorithm: str = RESEARCH_RESERVE_ALGORITHM):
    coordinator = Coordinator(directory)
    ledger, _ = coordinator.snapshot()
    state = ledger.state
    if (state.get("admitted_reserves") != [] or state["retired_families"] != ["elliptic-curve"]
            or algorithm != RESEARCH_RESERVE_ALGORITHM):
        raise NodeError("reserve admission requires the research profile and prior elliptic-curve retirement")
    body = ledger.transaction("admit_reserve", "governance", {"algorithm": algorithm})
    return _submit_research_governance(directory, coordinator, ledger, body, state["retired_families"])


def rotate(directory: Path, account: str):
    coordinator = Coordinator(directory)
    ledger, _ = coordinator.snapshot()
    if account not in ledger.state["accounts"]:
        raise NodeError("account is not registered")
    policy = ledger.state["accounts"][account]["policy"]
    retired = ledger.state["retired_families"]
    usable = [algorithm for algorithm in policy["keys"] if SUPPORTED_ALGORITHMS[algorithm].family not in retired]
    if len(usable) < policy["threshold"]:
        raise NodeError("retirement left fewer active families than this policy requires")
    algorithms = ledger.active_algorithms if "research_reserve" in ledger.genesis else usable
    keys = _keys_for_policy(directory, account, policy, coordinator.crypto, retired=retired)
    version = policy["version"] + 1
    recovery = Path(directory) / "pending" / f"{account}-rotation-v{version}.json"
    candidate = _wallet_path(directory, account, version)
    if recovery.exists():
        saved = read_json(recovery)
        if (type(saved) is not dict or type(saved.get("body")) is not dict
                or saved["body"].get("kind") != "rotate" or saved["body"].get("actor") != account
                or type(saved["body"].get("payload")) is not dict
                or type(saved["body"]["payload"].get("policy")) is not dict
                or saved["body"]["payload"]["policy"].get("version") != version):
            raise NodeError("pending rotation does not match the requested account and version")
        replacement = load_wallet(candidate, coordinator.crypto)
        if {algorithm: key.public_key for algorithm, key in replacement.items()} != saved["body"]["payload"]["policy"].get("keys"):
            raise NodeError("saved rotation does not match the durable replacement wallet")
        result = _activate_rotations(directory, coordinator, coordinator.resume(recovery))
        result["replacement_wallet"] = str(candidate)
        return result
    if candidate.exists():
        # A crash may occur after saving keys but before saving the envelope.
        # Reuse those keys rather than overwriting the only recovery material.
        replacement = load_wallet(candidate, coordinator.crypto)
        if set(replacement) != set(algorithms):
            raise NodeError("existing replacement wallet has the wrong family set")
    else:
        replacement = new_keys(coordinator.crypto, algorithms)
        save_wallet(candidate, replacement)
    proposed = make_policy(replacement.values(), version=version, threshold=policy["threshold"])
    body = ledger.transaction("rotate", account, {"policy": proposed})
    transaction = envelope(body,
        sign_message(coordinator.crypto, keys, tx_message(body), retired=retired, policy=policy),
        sign_message(coordinator.crypto, replacement, proof_message(body)))
    # Preserve both versions before requesting votes, so interrupted delivery can recover.
    write_json(recovery, transaction)
    result = _activate_rotations(directory, coordinator, coordinator.submit(transaction))
    result["replacement_wallet"] = str(candidate)
    return result


def rotate_validator(directory: Path, validator: str):
    """Enroll replacement keys under quorum approval and retain them for restart."""
    coordinator = Coordinator(directory)
    ledger, _ = coordinator.snapshot()
    state = ledger.state
    policy = state["validators"].get(validator)
    if policy is None or "research_reserve" not in ledger.genesis:
        raise NodeError("validator rotation helper requires a registered research-profile validator")
    version = policy["version"] + 1
    pending = Path(directory) / "pending" / f"governance-{state['governance_nonce']}.json"
    candidate = _wallet_path(directory, validator, version)
    if candidate.exists():
        replacement = load_wallet(candidate, coordinator.crypto)
        if set(replacement) != set(ledger.active_algorithms):
            raise NodeError("existing validator wallet has the wrong family set")
    else:
        if pending.exists():
            raise NodeError("the pending governance action requires its retained replacement wallet")
        replacement = new_keys(coordinator.crypto, ledger.active_algorithms)
        save_wallet(candidate, replacement)
    proposed = make_policy(replacement.values(), version=version, threshold=policy["threshold"])
    body = ledger.transaction("rotate_validator", "governance", {"validator": validator, "policy": proposed})
    proof = None if pending.exists() else sign_message(coordinator.crypto, replacement, proof_message(body))
    result = _submit_research_governance(directory, coordinator, ledger, body, state["retired_families"], proof)
    result = _activate_rotations(directory, coordinator, result)
    result["replacement_wallet"] = str(candidate)
    return result


def resume(directory: Path, pending_path: Path):
    coordinator = Coordinator(directory)
    result = coordinator.resume(pending_path)
    return _activate_rotations(directory, coordinator, result)
