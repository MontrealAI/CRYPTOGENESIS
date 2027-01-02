"""Fee accounting over already verified native transaction history."""

from .ledger import LedgerError, _integer


def certified_transaction_fee(packet, state, height):
    """Read the charge at this position in a verified history."""
    body = packet["body"]
    payload = body["payload"]
    fee = payload.get("fee", 0)
    if body["kind"] != "compute":
        return fee

    from sovereign_compute import evm, prague_state_intent

    from sovereign_compute import capacity_v6_intent
    profile = payload["input"].get("runtime")
    if payload["action"] not in evm.ACTIONS or profile not in (prague_state_intent.PROFILE, capacity_v6_intent.PROFILE):
        return fee

    from .submission import transaction_id

    # Prague V5 messages are exclusive blocks. Their post-state has the exact
    # receipt even when a later block drops it from the retained receipt window.
    receipt = state["compute"]["receipts"].get(transaction_id(packet))
    sponsor = payload.get("fee_sponsor", {}).get("account")
    if (receipt is None or receipt["height"] != height or receipt["action"] != payload["action"]
            or receipt.get("evm_profile") != profile or receipt.get("fee_sponsor") != sponsor
            or (receipt.get("capacity_meter", {}).get("settlement", {}).get("reserved_fee")
                if profile == capacity_v6_intent.PROFILE else receipt.get("evm_meter", {}).get("reserved_fee")) != fee):
        raise LedgerError("Prague V5 fee requires the exact certified Compute receipt")
    return _integer(receipt["fee"], 1, fee, "certified fee")
