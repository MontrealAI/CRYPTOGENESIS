"""Inspect buyer-specific, like-for-like native licence offers on certified test history."""

from cryptogenesis.codec import digest
from cryptogenesis.sdk import monetary_accounts
from cryptogenesis.ledger import LedgerError, _identifier, _integer
from . import native, omega_assets, omega_commerce, omega_graph


def _list(ledger, catalogue, buyer, capability, implementations, rights, terms):
    if ("omega_reserve" not in ledger.genesis or "financial_authority" in ledger.genesis
            or not omega_commerce.enabled(ledger.compute_config() or {})):
        raise LedgerError("this market requires an enrolled valueless native commerce history")
    _identifier(buyer, "buyer")
    config = ledger.genesis
    schedule = config.get("monetary_constitution", {}).get("vesting", {})
    custodians = set(monetary_accounts(config).values()) - set(schedule)
    custodians.add(config.get("native_fees", {}).get("collector"))
    if buyer in custodians:
        raise LedgerError("governed custody accounts cannot purchase market licences")
    spendable = None
    if buyer in schedule:
        from cryptogenesis import monetary_constitution
        locked = monetary_constitution.inspection(config, ledger.state, ledger.height)["vesting"][buyer]["locked"]
        spendable = ledger.state["accounts"][buyer]["balance"] - locked
    _identifier(capability, "requested capability")
    _integer(terms, 1, label="exact licence terms")
    if not isinstance(implementations, list) or not 1 <= len(implementations) <= omega_graph.MAX_INDEX:
        raise LedgerError("select a bounded list of reviewed implementations")
    for commitment in implementations:
        native.commitment(commitment)
    native.commitment(rights)
    accounts = {record["compute_id"]: name for name, record in ledger.state["accounts"].items()}
    views = omega_graph._catalogue(ledger, omega_graph._scoped_catalogue(catalogue, None), buyer)
    for view in views.values():
        document = view["description"]
        quote = view["principal"].get("paid_quote")
        if (not quote or not quote["amount"] or omega_commerce.payment_fields(quote)
                or quote["terms"] != terms or document["implementation"] not in implementations
                or document["rights"] != rights or capability not in document.get("capabilities", [])):
            continue
        contract = view["contract"]
        try:
            request = omega_assets.prepare(ledger, buyer, "buy-licence", contract, {"quote": quote})
            if spendable is not None and quote["amount"] + request["proposal"]["payload"]["fee"] > spendable:
                raise LedgerError("purchase and fee exceed this account's currently spendable balance")
        except LedgerError as error:
            # A valid listing can exceed this buyer's funds or conflict with existing rights.
            yield {"contract": contract, "seller": accounts[quote["seller"]], "reason": str(error)}, None
            continue
        fee = request["proposal"]["payload"]["fee"]
        row = {"contract": contract, "asset": view["id"], "seller": accounts[quote["seller"]],
               "price": quote["amount"], "fee": fee, "total": quote["amount"] + fee,
               "fee_per_price_bps_rounded_up": str((fee * 10_000 + quote["amount"] - 1) // quote["amount"]),
               "implementation": document["implementation"], "qualification": view["qualification"],
               "rights": rights, "terms": terms, "deadline": quote["deadline"],
               "quote_commitment": digest("sov-reviewed-market-quote-v1", {
                   "asset": view["id"], "buyer": buyer, "quote": omega_graph.quote_commitment(quote)})}
        yield row, request


def offers(ledger, catalogue, buyer, *, capability, implementations, rights, terms):
    """Display exact comparable quotes including the fee. Listing confers no signing authority."""
    checked = list(_list(ledger, catalogue, buyer, capability, implementations, rights, terms))
    rows = [row for row, request in checked if request is not None]
    unavailable = [row for row, request in checked if request is None]
    return {"chain": ledger.chain_id, "root": ledger.state_commitment(), "height": ledger.height,
            "buyer": buyer, "capability": capability, "unavailable": unavailable,
            "offers": sorted(rows, key=lambda row: (row["total"], row["contract"]))}


def purchase(ledger, catalogue, buyer, *, capability, implementations, rights, terms,
             contract, quote_commitment, expected_root, max_total, max_fee=None, max_fee_bps=None):
    """Prepare only the explicitly selected purchase within the buyer's full debit limit."""
    if expected_root != ledger.state_commitment():
        raise LedgerError("certified market head changed; inspect the offers again")
    _integer(contract, 1, label="selected market contract")
    _integer(max_total, label="maximum total debit")
    for limit in (max_fee, max_fee_bps):
        if limit is not None:
            _integer(limit, label="buyer network-fee limit")
    for row, request in _list(ledger, catalogue, buyer, capability, implementations, rights, terms):
        if request is not None and row["contract"] == contract and row["quote_commitment"] == quote_commitment:
            if row["total"] > max_total:
                raise LedgerError("signed-intent cost exceeds selected budget")
            if ((max_fee is not None and row["fee"] > max_fee) or
                    (max_fee_bps is not None and row["fee"] * 10_000 > max_fee_bps * row["price"])):
                raise LedgerError("licence network fee exceeds the buyer’s consented limit")
            return request
    raise LedgerError("selected offer does not match the buyer, requirements and reviewed commitment")
