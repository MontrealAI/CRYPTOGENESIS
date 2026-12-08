"""Consensus rules for purpose-bound SOV reserve transfers."""

from copy import deepcopy
import re

from .codec import digest
from .ledger import LedgerError, _identifier, _integer, _object
from .sov_constitution import ALLOCATION_BPS


SCHEMA = "sovereign.founder-authority.v2"
FIELD = "reserve_mandates"
PAYMENT_FIELD = "reserve_mandate"
SET = "set_reserve_mandate"
REVOKE = "revoke_reserve_mandate"
ROLES = frozenset(role for role, _ in ALLOCATION_BPS if role != "founder")
TERMS = {"purpose", "recipients", "total_atoms", "per_payment_atoms", "from_height", "through_height"}
_COMMITMENT = re.compile(r"[0-9a-f]{96}:[0-9a-f]{96}")


def _record(role, account, terms, state, *, version, first_height):
    """Bind one spending limit to the reserve's exact native account."""
    _object(terms, TERMS, "constitutional reserve mandate")
    if type(terms["purpose"]) is not str or not _COMMITMENT.fullmatch(terms["purpose"]):
        raise LedgerError("reserve mandate requires a commitment to its reviewed purpose")
    recipients = terms["recipients"]
    if type(recipients) is not list:
        raise LedgerError("reserve mandate requires an ordered list of native recipients")
    names = [_identifier(name, "reserve mandate recipient") for name in recipients]
    if names != sorted(set(names)) or account in names or any(name not in state["accounts"] for name in names):
        raise LedgerError("reserve mandate recipients must be distinct existing accounts apart from the reserve")
    limit = _integer(terms["total_atoms"], 0, state["accounts"][account]["balance"], "reserve mandate ceiling")
    per_payment = _integer(terms["per_payment_atoms"], int(limit > 0), limit, "reserve mandate per-payment ceiling")
    if bool(names) != bool(per_payment):
        raise LedgerError("a funded reserve mandate needs named recipients and a held mandate needs an empty list")
    start = _integer(terms["from_height"], first_height, label="reserve mandate start")
    _integer(terms["through_height"], start, label="reserve mandate expiry")
    scope = {"role": role, "account": account, "version": _integer(version, 1, label="reserve mandate version"),
             "terms": deepcopy(terms)}
    return {**scope, "id": digest("sovereign-native-reserve-mandate-v1", scope),
            "spent_atoms": 0, "revoked": False}


def configure(state, enrollment):
    terms = _object(enrollment[FIELD], ROLES, "opening constitutional reserve mandates")
    bindings = enrollment["allocation_accounts"]
    return {bindings[role]: _record(role, bindings[role], policy, state, version=1, first_height=1)
            for role, policy in terms.items()}


def decide(state, authority, enrollment, payload, height):
    mandate_type = payload["decision"]
    fields = {"decision", "role", "predecessor"}
    if mandate_type == SET:
        fields |= {"terms", "expected_spent_atoms"}
    _object(payload, fields, "reserve mandate decision")
    role = _identifier(payload["role"], "reserve mandate role")
    if role not in ROLES or FIELD not in authority:
        raise LedgerError("reserve mandate decision requires an enrolled constitutional reserve")
    account = enrollment["allocation_accounts"][role]
    current = authority[FIELD][account]
    if payload["predecessor"] != current["id"]:
        raise LedgerError("reserve mandate predecessor differs from the current certified mandate")
    if mandate_type == REVOKE:
        current["revoked"] = True
        return
    spent = _integer(payload["expected_spent_atoms"], label="expected reserve spending")
    if spent != current["spent_atoms"]:
        raise LedgerError("reserve spending changed since the successor mandate was reviewed")
    authority[FIELD][account] = _record(role, account, payload["terms"], state,
                                        version=current["version"] + 1, first_height=height + 1)


def charge(mandate, body, height):
    """Charge the gross debit to the exact live mandate before ledger execution."""
    payload = body["payload"]
    if (body["kind"] != "transfer" or payload.get(PAYMENT_FIELD) != mandate["id"]
            or "fee_sponsor" in payload):
        raise LedgerError("reserve spending requires a transfer under its exact certified mandate")
    terms = mandate["terms"]
    if mandate["revoked"] or not terms["from_height"] <= height <= terms["through_height"]:
        raise LedgerError("reserve mandate is revoked or outside its certified window")
    if payload.get("to") not in terms["recipients"]:
        raise LedgerError("payment recipient is outside the signed reserve mandate")
    amount = _integer(payload.get("amount"), 1, label="reserve payment amount")
    fee = _integer(payload.get("fee"), label="reserve payment fee")
    debit = amount + fee
    if debit > terms["per_payment_atoms"] or debit > terms["total_atoms"] - mandate["spent_atoms"]:
        raise LedgerError("reserve payment and fee exceed the signed spending ceiling")
    mandate["spent_atoms"] += debit
