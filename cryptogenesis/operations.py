"""Explicit local operator actions. No background key use or AI execution."""

from pathlib import Path

from .crypto import ALGORITHMS
from .ledger import envelope, make_policy, proof_message, tx_message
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
    """Recover a matching durable version after a lost delivery acknowledgement."""
    active = {name: public for name, public in policy["keys"].items()
              if ALGORITHMS[name].family not in retired}
    for path in (_wallet_path(directory, identity), _wallet_path(directory, identity, policy["version"])):
        if not path.exists():
            continue
        keys = load_wallet(path, crypto)
        matches = {name: key.public_key for name, key in keys.items() if ALGORITHMS[name].family not in retired}
        if matches == active:
            return keys
    raise NodeError("no durable wallet matches the account's verified current policy")


def _activate_rotations(directory, coordinator, result):
    activated = []
    if not result["committed_nodes"]:
        result["activated_wallets"] = activated
        return result
    ledger, _ = coordinator.snapshot()
    for item in result["block"]["body"]["transactions"]:
        body = item["body"]
        if body["kind"] != "rotate":
            continue
        account = body["actor"]
        proposed = body["payload"]["policy"]
        current = ledger.state["accounts"].get(account)
        if current is None or current["policy"] != proposed:
            # An old recovery artifact must never roll back a newer wallet.
            continue
        candidate = _wallet_path(directory, account, proposed["version"])
        keys = load_wallet(candidate, coordinator.crypto)
        if {algorithm: key.public_key for algorithm, key in keys.items()} != proposed["keys"]:
            raise NodeError("replacement wallet does not match the verified current policy")
        save_wallet(_wallet_path(directory, account), keys, replace=True)
        activated.append(account)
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


def retire(directory: Path, family: str):
    coordinator = Coordinator(directory)
    ledger, _ = coordinator.snapshot()
    body = ledger.transaction("retire_family", "governance", {"family": family})
    retired = ledger.governance_retired_families(family)
    approvals = {}
    for validator, policy in ledger.state["validators"].items():
        try:
            keys = _keys_for_policy(directory, validator, policy, coordinator.crypto, retired=retired)
            signatures = sign_message(coordinator.crypto, keys, tx_message(body), retired=retired, policy=policy)
            if len({ALGORITHMS[algorithm].family for algorithm in signatures}) >= policy["threshold"]:
                approvals[validator] = signatures
        except (OSError, ValueError):
            continue
    if len(approvals) < 3:
        raise NodeError("retirement requires three validators with usable authorized keys")
    return coordinator.submit(envelope(body, approvals=approvals))


def rotate(directory: Path, account: str):
    coordinator = Coordinator(directory)
    ledger, _ = coordinator.snapshot()
    if account not in ledger.state["accounts"]:
        raise NodeError("account is not registered")
    policy = ledger.state["accounts"][account]["policy"]
    retired = ledger.state["retired_families"]
    algorithms = [algorithm for algorithm in policy["keys"] if ALGORITHMS[algorithm].family not in retired]
    if len(algorithms) < policy["threshold"]:
        raise NodeError("retirement left fewer active families than this policy requires")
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


def resume(directory: Path, pending_path: Path):
    coordinator = Coordinator(directory)
    result = coordinator.resume(pending_path)
    return _activate_rotations(directory, coordinator, result)
