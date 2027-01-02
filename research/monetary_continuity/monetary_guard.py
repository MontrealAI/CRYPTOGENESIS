"""TEST profile only. Retire consumed keys and preserve four committed service claims."""
from .codec import digest
from .ledger import LedgerError

SERVICES = {
    "frontier-reserve": ("service-0", "verified-discovery"),
    "network-security": ("service-1", "operation"),
    "ecosystem": ("service-2", "builder"),
    "treasury": ("service-3", "continuity"),
}


def key_ids(state):
    result = set()
    for role in (*SERVICES, "founder"):
        row = state["accounts"][role]
        for policy in (row["policy"], row.get("recovery", {})):
            result.update(digest("retired-money-key", k) for k in policy.get("keys", {}).values())
    return result


def reconcile(state, body, height, previous):
    log = state["r31"]
    retired = set(log.get("retired_credentials", []))
    active = key_ids(state)
    if retired.intersection(active):
        raise LedgerError("retired TEST credential")
    log["retired_credentials"] = sorted(retired | (previous - active))
    mandates = state["founder_authority"]["reserve_mandates"]
    receipts = log.setdefault("discharged", {})
    for role,(recipient, purpose) in SERVICES.items():
        mandate = mandates[role]
        terms = mandate["terms"]
        claim = dict(id="due-"+role, payer=role, recipient=recipient, purpose=purpose,
                     rank=1, net=100, fee=9)
        if terms["purpose"] != digest("test-claim",claim):
            raise LedgerError("preserve committed purpose")
        q = body["payload"]
        payment = body["kind"] == "transfer" and body["actor"] == role and q["to"] == recipient
        if role in receipts:
            if payment:
                raise LedgerError("already discharged TEST claim")
            continue
        if payment:
            if (q["amount"],q["fee"]) != (claim["net"],claim["fee"]):
                raise LedgerError("exact funded claim required")
            receipts[role] = dict(height=height, payment=digest("claim-payment",body))
        elif (body["kind"] == "transfer" and body["actor"] == role and
              (terms["total_atoms"]-mandate["spent_atoms"] < 109 or state["accounts"][role]["balance"] < 109)):
            raise LedgerError("unpaid TEST claim would lose coverage")
    if log["stopped"] and set(receipts) != set(SERVICES):
        raise LedgerError("unreconciled TEST claims")
