"""Retain approved native roster support until its exact certified payment."""

from . import reserve_mandates
from .codec import digest
from .ledger import LedgerError


FIELD = "validator_roster_budget_continuity"
PROFILE = "sovereign.sov-roster-budget-continuity.v1"
CUMULATIVE_PROFILE = "sovereign.sov-roster-budget-continuity.v2"
PAYMENT_FIELD = "roster_liability"


def configure(genesis):
    profile = genesis[FIELD]
    if profile not in (PROFILE, CUMULATIVE_PROFILE):
        raise LedgerError("unsupported native roster budget continuity profile")
    record = {"reserve": genesis["founder_authority"]["allocation_accounts"]["network-security"], "outstanding": {},
              "settled_count": 0, "settled_commitment": None}
    if profile == CUMULATIVE_PROFILE:
        record["profile"] = profile
    return record


def committed_payments(record, height):
    """Project unpaid claims at their due height or earliest next settlement."""
    if record.get("profile") != CUMULATIVE_PROFILE:
        return []
    return [(max(item["due_height"], height + 1), item["recipient"], item["amount"], item["fee"])
            for item in record["outstanding"].values()]


def propose(record, payments, *, chain_id, height, mandate, budget, fee):
    """Book one reviewed reserve schedule while retaining all unpaid commitments."""
    cumulative = record.get("profile") == CUMULATIVE_PROFILE
    if record["outstanding"] and not cumulative:
        raise LedgerError("the earlier native roster funding commitments are still outstanding")
    scope = {"chain_id": chain_id, "approved_height": height, "reserve": record["reserve"],
             "mandate": mandate, "budget": budget, "fee": fee}
    outstanding = record["outstanding"].copy()
    reserved = {(item["due_height"], item["recipient"]) for item in outstanding.values()}
    for due, recipient, amount in payments:
        if cumulative and (due, recipient) in reserved:
            raise LedgerError("native roster funding already reserves that recipient and due height")
        entry = {**scope, "recipient": recipient, "amount": amount, "due_height": due}
        identity = digest("native-roster-liability-v1", entry)
        if identity in outstanding:
            raise LedgerError("duplicate native roster funding commitment")
        outstanding[identity] = entry
        reserved.add((due, recipient))
    return outstanding


def check_target(record, payload, height):
    """Match the owner's exact proposed transfer to a still-unpaid due item."""
    identity = payload[PAYMENT_FIELD]
    item = record["outstanding"].get(identity) if type(identity) is str else None
    if item is None:
        raise LedgerError("reserve payment does not name an outstanding native roster liability")
    if (payload["to"], payload["amount"], payload["fee"]) != (item["recipient"], item["amount"], item["fee"]):
        raise LedgerError("reserve payment differs from the exact native roster liability")
    if height < item["due_height"]:
        raise LedgerError("the certified native roster liability is not yet due")


def account_for_transfer(state, body, height):
    """Reconcile only after the existing reserve authority has executed the transfer."""
    record = state[FIELD]
    reserve = record["reserve"]
    if body["kind"] != "transfer" or body["actor"] != reserve:
        return
    payload = body["payload"]
    outstanding = record["outstanding"]
    settlement = PAYMENT_FIELD in payload
    if settlement:
        identity = payload[PAYMENT_FIELD]
        del outstanding[identity]
        record["settled_commitment"] = digest("native-roster-liability-settlement-v1", {
            "previous": record["settled_commitment"], "liability": identity, "height": height, "transaction": body,
        })
        record["settled_count"] += 1
    held = sum(item["amount"] + item["fee"] for item in outstanding.values())
    if held > state["accounts"][reserve]["balance"]:
        raise LedgerError("reserve payment would debit liquidity committed to outstanding native roster liabilities")
    current = state["founder_authority"][reserve_mandates.FIELD][reserve]
    if not settlement and held > current["terms"]["total_atoms"] - current["spent_atoms"]:
        raise LedgerError("reserve payment would use mandate capacity committed to outstanding native roster liabilities")
