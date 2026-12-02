"""Bounded account enrollment under a single sponsoring authorization."""

from . import native_accounts
from .codec import canonical, digest
from .ledger import LedgerError, MAX_NATIVE_BATCH_BYTES, _identifier, _integer, _object


MAX_ENROLLMENTS = 7
DOMAIN = b"CRYPTOGENESIS/native-enrollment-possession/v1\x00"


def possession_message(intent, account):
    return DOMAIN + canonical({"intent": intent, "account": account})


def intent_id(body):
    return digest("native-sponsor-accounts-v1", body)


def apply(ledger, state, item):
    if native_accounts.reservation(state) is None or "native_fees" not in ledger._genesis:
        raise LedgerError("sponsored account batches require governed native account state and fees")
    body = item["body"]
    actor = body["actor"]
    payload = _object(body["payload"], {"accounts", "fee"}, "sponsored account batch")
    rows = payload["accounts"]
    if (type(rows) is not list or not 1 <= len(rows) <= MAX_ENROLLMENTS
            or len(canonical(item)) > MAX_NATIVE_BATCH_BYTES):
        raise LedgerError("sponsored account batch exceeds its operation budget")
    fee = _integer(payload["fee"], label="signed registration fee")
    names = [_identifier(_object(row, {"account", "amount", "policy"}, "sponsored account")["account"])
             for row in rows]
    if names != sorted(set(names)) or set(item["proof"]) != set(names):
        raise LedgerError("choose distinct ordered account identities with exact individual proofs")
    accounts = state["accounts"]
    if len(accounts) + len(rows) > ledger.account_capacity:
        raise LedgerError("sponsored account batch exceeds the active reservation")
    intent = intent_id(body)
    retired = state["retired_families"]
    for row in rows:
        name, amount, _, policy = ledger._payment(state, "sponsor_account", actor, {**row, "fee": fee})
        ledger._authorize(policy, item["proof"][name], possession_message(intent, name), retired, all_keys=True)
        accounts[name] = {"balance": amount, "nonce": 0, "policy": policy}
        if "compute" in state:
            accounts[name]["compute_id"] = len(accounts)
        accounts[actor]["balance"] -= amount + fee
        if fee:
            for payee, credit in ledger.split_fee(state, fee).items():
                if credit and not ledger._account_ready(accounts[payee], set(retired)):
                    raise LedgerError("fee payout would strand funds in an inactive policy")
                accounts[payee]["balance"] += credit
