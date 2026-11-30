"""Deterministic account and policy transitions for the GENESIS testnet."""

from copy import deepcopy
import re

from . import codec, crypto

MAX_VALUE = codec.MAX_SAFE_INTEGER
IDENTIFIER = re.compile(r"[A-Za-z0-9._-]{1,64}", re.ASCII)


class LedgerError(ValueError):
    """A genesis configuration or transaction violates a ledger rule."""


def _require_fields(value, expected, description):
    if type(value) is not dict or value.keys() != set(expected):
        raise LedgerError(f"invalid {description} fields")


def _identifier(value, description):
    if type(value) is not str or not IDENTIFIER.fullmatch(value):
        raise LedgerError(f"invalid {description}")


def _integer(value, description, minimum=0):
    if type(value) is not int or not minimum <= value <= MAX_VALUE:
        raise LedgerError(f"invalid {description}")


def _validate_keys(keys, required):
    if type(keys) is not dict or keys.keys() != set(required):
        raise LedgerError("credential set must match the active families")
    if not crypto.validate_public_keys(keys, required):
        raise LedgerError("invalid credential set")


def _distinct_keys(keys, existing):
    if existing.intersection(keys.values()):
        raise LedgerError("credentials already belong to an independent identity")
    existing.update(keys.values())


def account_id(keys):
    """Derive the stable ID from the account's initial public credentials."""
    return codec.digest({"type": "cryptogenesis/account-id/v1", "keys": keys})


def tx_message(body):
    return codec.message("ledger-authorization/v1", body)


def proof_message(body):
    return codec.message("ledger-credential-possession/v1", body)


def genesis_state(genesis):
    """Validate a public genesis document and construct its initial state."""
    _require_fields(genesis, ("network", "accounts", "validators", "council"), "genesis")
    _identifier(genesis["network"], "network identifier")
    if type(genesis["validators"]) is not dict or len(genesis["validators"]) < 4:
        raise LedgerError("genesis requires at least four validators")
    if type(genesis["accounts"]) is not dict:
        raise LedgerError("invalid account table")

    active = list(crypto.ALGORITHMS)
    known_keys = set()
    _validate_keys(genesis["council"], active)
    _distinct_keys(genesis["council"], known_keys)

    for validator_id, keys in genesis["validators"].items():
        _identifier(validator_id, "validator identifier")
        _validate_keys(keys, active)
        _distinct_keys(keys, known_keys)

    accounts = {}
    issued = 0
    for identifier, account in genesis["accounts"].items():
        _identifier(identifier, "account identifier")
        _require_fields(account, ("balance", "keys"), "genesis account")
        _integer(account["balance"], "balance")
        _validate_keys(account["keys"], active)
        _distinct_keys(account["keys"], known_keys)
        issued += account["balance"]
        _integer(issued, "total issuance")
        accounts[identifier] = {
            "balance": account["balance"],
            "keys": dict(account["keys"]),
            "nonce": 0,
            "recovery": {},
        }

    return {
        "network": genesis["network"],
        "genesis_hash": codec.digest(genesis),
        "epoch": 0,
        "active": active,
        "retired": [],
        "council": dict(genesis["council"]),
        "policy_nonce": 0,
        "validators": deepcopy(genesis["validators"]),
        "accounts": accounts,
        "issued": issued,
    }


def _authorize(keys, payload, signatures, active, threshold=2):
    if not crypto.verify(keys, payload, signatures, allowed=active, threshold=threshold):
        raise LedgerError("authorization rejected")


def _check_nonce(nonce, expected):
    _integer(nonce, "nonce")
    if nonce != expected or nonce == MAX_VALUE:
        raise LedgerError("unexpected or exhausted nonce")


def _lookup(state, identifier):
    _identifier(identifier, "account identifier")
    if identifier not in state["accounts"]:
        raise LedgerError("unknown account")
    return state["accounts"][identifier]


def _enforce_unique_keys(state, new_keys, account=None, slot=None):
    known_keys = set(state["council"].values())
    for keys in state["validators"].values():
        known_keys.update(keys.values())
    for identifier, current in state["accounts"].items():
        for key_slot in ("keys", "recovery"):
            if identifier != account or key_slot != slot:
                known_keys.update(current[key_slot].values())
    _distinct_keys(new_keys, known_keys)


def _retire(state, body, signatures):
    _check_nonce(body["nonce"], state["policy_nonce"])
    if body["algorithm"] not in state["active"] or len(state["active"]) <= 2:
        raise LedgerError("retirement must leave two approved families")
    survivors = [algorithm for algorithm in state["active"] if algorithm != body["algorithm"]]
    _authorize(state["council"], tx_message(body), signatures, survivors)
    updated = dict(state)
    updated["active"] = survivors
    updated["retired"] = [*state["retired"], body["algorithm"]]
    updated["epoch"] += 1
    updated["policy_nonce"] += 1
    return updated


def _create(state, body, signatures):
    active = state["active"]
    keys = body["keys"]
    _validate_keys(keys, active)
    identifier = body["account"]
    if identifier != account_id(keys) or identifier in state["accounts"]:
        raise LedgerError("account identifier is unavailable or does not match its credentials")
    _authorize(keys, tx_message(body), signatures, active, len(active))
    _enforce_unique_keys(state, keys)
    updated = _update_accounts(state)
    updated["accounts"][identifier] = {"balance": 0, "keys": dict(keys), "nonce": 0, "recovery": {}}
    return updated


def _update_accounts(state):
    return {**state, "accounts": dict(state["accounts"])}


def _transfer(state, body, signatures):
    sender = _lookup(state, body["account"])
    recipient = _lookup(state, body["to"])
    _check_nonce(body["nonce"], sender["nonce"])
    _integer(body["amount"], "amount", minimum=1)
    if body["account"] == body["to"] or body["amount"] > sender["balance"]:
        raise LedgerError("invalid recipient or insufficient balance")
    _authorize(sender["keys"], tx_message(body), signatures, state["active"])
    amount = body["amount"]
    updated = _update_accounts(state)
    updated["accounts"][body["account"]] = {
        **sender, "balance": sender["balance"] - amount, "nonce": sender["nonce"] + 1,
    }
    updated["accounts"][body["to"]] = {**recipient, "balance": recipient["balance"] + amount}
    return updated


def _change_credentials(state, body, tx):
    account = _lookup(state, body["account"])
    _check_nonce(body["nonce"], account["nonce"])
    active = state["active"]
    kind = body["kind"]
    authorization_slot = "recovery" if kind == "recover" else "keys"
    _authorize(account[authorization_slot], tx_message(body), tx["signatures"], active)
    keys = body["keys"]
    _validate_keys(keys, active)
    _authorize(keys, proof_message(body), tx["proof"], active, len(active))
    replacement_slot = "recovery" if kind == "set_recovery" else "keys"
    _enforce_unique_keys(state, keys, body["account"], replacement_slot)

    updated = _update_accounts(state)
    record = {**account, replacement_slot: dict(keys), "nonce": account["nonce"] + 1}
    if kind == "recover":
        record["recovery"] = {}
    updated["accounts"][body["account"]] = record
    return updated


def _clear_recovery(state, body, signatures):
    account = _lookup(state, body["account"])
    _check_nonce(body["nonce"], account["nonce"])
    _authorize(account["keys"], tx_message(body), signatures, state["active"])
    updated = _update_accounts(state)
    updated["accounts"][body["account"]] = {
        **account, "recovery": {}, "nonce": account["nonce"] + 1,
    }
    return updated


BASE_FIELDS = ("kind", "network", "genesis_hash", "epoch")
ACCOUNT_FIELDS = (*BASE_FIELDS, "account", "nonce")
OPERATION_FIELDS = {
    "create": (*BASE_FIELDS, "account", "keys"),
    "transfer": (*ACCOUNT_FIELDS, "to", "amount"),
    "rotate": (*ACCOUNT_FIELDS, "keys"),
    "set_recovery": (*ACCOUNT_FIELDS, "keys"),
    "recover": (*ACCOUNT_FIELDS, "keys"),
    "clear_recovery": ACCOUNT_FIELDS,
    "retire": (*BASE_FIELDS, "nonce", "algorithm"),
}


def transition(state, tx):
    """Apply one strictly encoded transaction without changing the input state."""
    if type(tx) is not dict or type(tx.get("body")) is not dict:
        raise LedgerError("invalid transaction envelope")
    body = tx["body"]
    kind = body.get("kind")
    if type(kind) is not str or kind not in OPERATION_FIELDS:
        raise LedgerError("unknown operation")
    _require_fields(body, OPERATION_FIELDS[kind], "operation")
    _integer(body["epoch"], "epoch")
    if (body["network"] != state["network"] or body["genesis_hash"] != state["genesis_hash"]
            or body["epoch"] != state["epoch"]):
        raise LedgerError("transaction targets a different genesis, network, or policy epoch")
    fields = ("body", "signatures")
    if kind in ("rotate", "set_recovery", "recover"):
        _require_fields(tx, (*fields, "proof"), "transaction")
        return _change_credentials(state, body, tx)

    _require_fields(tx, fields, "transaction")
    if kind == "create":
        return _create(state, body, tx["signatures"])
    if kind == "transfer":
        return _transfer(state, body, tx["signatures"])
    if kind == "clear_recovery":
        return _clear_recovery(state, body, tx["signatures"])
    return _retire(state, body, tx["signatures"])
