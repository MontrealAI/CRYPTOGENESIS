"""Authorize one bounded successor Job against a certified valueless native licence sale."""

from base64 import b32encode
import re

from cryptogenesis import native_accounts
from cryptogenesis.ledger import LedgerError, _identifier, _integer, _object
from cryptogenesis.submission import transaction_id
from . import native_jobs, omega_commerce

ACTION = "capital_reinvest"
PREFIX = "capital."
FIELD = "capital_reinvestment"
PROFILE = "sov-test-sale-reinvestment-v1"
HASH = re.compile(r"[0-9a-f]{64}\Z")
COST_ACTIONS = {"deploy", "upgrade", omega_commerce.OFFER}
TERMS = native_jobs.COMMISSION - {"job"}
DEDUCTIONS = {"expense_receipts", "expenses_units", "cost_evidence", "refund_units", "refund_reserve_units"}


def _hash(value):
    if type(value) is not str or not HASH.fullmatch(value):
        raise LedgerError("expected a SHA-256 commitment")
    return value


def job_id(source):
    source = transaction_id(source) if type(source) is dict else _hash(source)
    return PREFIX + b32encode(bytes.fromhex(source)).decode("ascii").rstrip("=").lower()


def _enabled(ledger):
    if ledger.genesis.get(FIELD) != PROFILE or "financial_authority" in ledger.genesis:
        raise LedgerError("capital requires explicit enrollment under the valueless native commerce profile")


def stamp(ledger, state, body, receipt):
    """Seal actual sale proceeds and seller-paid eligible fee identity with the original Compute receipt."""
    if FIELD not in state:
        return
    payload = body["payload"]
    action, data = payload["action"], payload["input"]
    if action not in COST_ACTIONS | {omega_commerce.BUY}:
        return
    fee_payer = payload.get("fee_sponsor", {}).get("account", body["actor"])
    receipt["capital_fee"] = {"payer": fee_payer, "contract": data["contract"]}
    if action == omega_commerce.BUY and receipt["status"] == "committed" and not omega_commerce.payment_fields(data):
        seller = native_accounts.compute_name(state["accounts"], data["seller"])
        if seller is None:
            raise LedgerError("committed licence sale has no registered seller")
        receipt["capital_sale"] = {"buyer": body["actor"], "seller": seller, "gross": data["amount"]}


def validate_source(state, receipt):
    action = receipt["action"]
    if action not in COST_ACTIONS | {omega_commerce.BUY}:
        return set()
    fee = _object(receipt.get("capital_fee"), {"payer", "contract"}, "certified expense")
    accounts = state["accounts"]
    if fee["payer"] not in accounts or str(_integer(fee["contract"], 1, label="capital contract")) not in state["compute"]["contracts"]:
        # A reverted deployment can reference an uncreated contract.
        if fee["payer"] not in accounts or receipt["status"] != "reverted":
            raise LedgerError("capital fee names an unknown payer or contract")
    fields = {"capital_fee"}
    if "capital_sale" in receipt:
        fields.add("capital_sale")
        sale = _object(receipt["capital_sale"], {"buyer", "seller", "gross"}, "certified native sale")
        if (action != omega_commerce.BUY or receipt["status"] != "committed" or sale["seller"] not in accounts
                or sale["buyer"] not in accounts or sale["seller"] == sale["buyer"]):
            raise LedgerError("capital source is not a settled native licence sale")
        _integer(sale["gross"], 1, label="native sale proceeds")
    return fields


def _deductions(data):
    costs = data["expense_receipts"]
    if (type(costs) is not list or len(costs) > 4 or any(type(k) is not str or not HASH.fullmatch(k) for k in costs) or sorted(set(costs)) != costs):
        raise LedgerError("use up to four distinct, sorted certified expense receipts per allocation")
    for label in ("expenses_units", "refund_units", "refund_reserve_units"):
        _integer(data[label], label=label)
    if data["expenses_units"]:
        _hash(data["cost_evidence"])
    elif data["cost_evidence"] is not None:
        raise LedgerError("unexpected expense basis for zero declared expenses")


def _terms(data):
    _object(data, {"purchase", "successor", *DEDUCTIONS}, "seller-signed capital terms")
    _hash(data["purchase"])
    _object(data["successor"], TERMS, "successor Job")
    _deductions(data)


def accounting(basis, principal):
    allocated = (principal + basis["sale_fee_units"] + basis["reinvestment_fee_units"] + sum(basis["fees"].values())
                 + basis["expenses_units"] + basis["refund_units"] + basis["refund_reserve_units"])
    if allocated > basis["gross"]:
        raise LedgerError("capital escrow and deductions exceed realized native proceeds")
    return {"gross_units": str(basis["gross"]), "successor_units": str(principal),
            "unallocated_units": str(basis["gross"] - allocated), "financial_external_revenue": "0"}


def apply(ledger, state, actor, payload, height):
    from .native import _payment
    _enabled(ledger)
    if "fee_sponsor" in payload:
        raise LedgerError("capital allocation fee must be authorized by the seller")
    data = payload["input"]
    _terms(data)
    source = data["purchase"]
    job = job_id(source)
    compute = state["compute"]
    receipt = compute["receipts"].get(source, {})
    sale = receipt.get("capital_sale")
    if not sale or sale["seller"] != actor or receipt["height"] >= height:
        raise LedgerError("seller needs the prior certified native purchase receipt")
    if source in state.get("contribution_pool", {}).get("sale_assignments", {}):
        raise LedgerError("this source was assigned to contribution funding")
    if job in compute["jobs"]:
        raise LedgerError("this source was already allocated to a successor Job")
    from cryptogenesis.monetary_constitution import monetary_identities
    reserved_accounts = monetary_identities(ledger.genesis) | set(state["governors"]) | set(state["validators"])
    reserved_accounts.update(state.get("validator_payees", {}).values())
    if {actor, sale["buyer"]} & reserved_accounts:
        raise LedgerError("designated allocation accounts cannot originate commercial capital")
    roles = {actor, *[data["successor"][k] for k in ("worker", "reviewer", "arbiter")]}
    owners = ledger.genesis["omega_reserve"]["affiliations"]
    if (len(roles) != 4 or roles & reserved_accounts or
            (sale["buyer"] in owners and owners[sale["buyer"]] == owners.get(actor)) or
            len({owners.get(role, role) for role in roles}) != 4):
        raise LedgerError("capital requires distinct successor roles and excludes enrolled affiliates")
    fees = {}
    contract = receipt["capital_fee"]["contract"]
    costs_used = {key for entry in compute["jobs"].values() for key in entry.get("capital", {}).get("fees", {})}
    for key in data["expense_receipts"]:
        cost = compute["receipts"].get(key, {})
        if (key in costs_used or cost.get("action") not in COST_ACTIONS or cost.get("height", height) >= height
                or cost.get("capital_fee") != {"payer": actor, "contract": contract}):
            raise LedgerError("expense must be a distinct certified seller fee for the same operating asset")
        fees[key] = cost["fee"]
    sale_fee = receipt["fee"] if receipt["capital_fee"]["payer"] == actor else 0
    basis = {"purchase": source, "buyer": sale["buyer"], "gross": sale["gross"], "contract": contract, "fees": fees,
             "sale_fee_units": sale_fee, "reinvestment_fee_units": payload["fee"],
             **{name: data[name] for name in DEDUCTIONS - {"expense_receipts"}}}
    terms = {"job": job, **data["successor"]}
    principal = _integer(terms["amount"], 1, label="successor escrow")
    accounting(basis, principal)
    if state["accounts"][actor]["balance"] < principal + data["refund_units"]:
        raise LedgerError("seller funds do not cover the successor and actual buyer refund")
    native_jobs._commission(state, actor, job, terms, height, capital=True)
    if data["refund_units"]:
        state["accounts"][actor]["balance"] -= data["refund_units"]
        _payment(ledger, state, sale["buyer"], data["refund_units"])
    compute["jobs"][job]["capital"] = basis


def validate_job(identity, job, accounts):
    basis = _object(job["capital"], {"purchase", "buyer", "gross", "contract", "fees", "sale_fee_units",
                   "reinvestment_fee_units", *DEDUCTIONS - {"expense_receipts"}}, "capital disposition")
    fees = _object(basis["fees"], label="eligible seller fees")
    _deductions({**basis, "expense_receipts": sorted(fees)})
    for amount in fees.values():
        _integer(amount, label="seller fee")
    for field in ("gross", "contract", "reinvestment_fee_units"):
        _integer(basis[field], 1, label=field)
    _integer(basis["sale_fee_units"], label="seller sale fee")
    if (identity != job_id(basis["purchase"]) or basis["buyer"] not in accounts or basis["buyer"] == job["sponsor"]
            or "meter" in job or "milestone" in job):
        raise LedgerError("capital disposition cannot be rebound to another source or payer")
    accounting(basis, job["amount"])


def prepare(ledger, seller, purchase_packet, successor, *, expense_receipts=(), expenses_units=0,
            cost_evidence=None, refund_units=0, refund_reserve_units=0):
    """Prepare an unsigned wallet proposal and preflight the actual pinned source, fees, refund and escrow."""
    from . import native_sdk
    _enabled(ledger)
    # Verify the submitted original packet against its native licence receipt at this head.
    purchase = omega_commerce.purchase_receipt(ledger, purchase_packet)["settlement"]
    if ("paid_test_units" not in purchase or not purchase["paid_test_units"] or
            ledger.state["accounts"].get(seller, {}).get("compute_id") != purchase["seller_id"]):
        raise LedgerError("the proposed signer did not receive this certified native purchase")
    data = {"purchase": purchase["transaction"], "successor": successor, "expense_receipts": sorted(expense_receipts),
            "expenses_units": expenses_units, "cost_evidence": cost_evidence, "refund_units": refund_units,
            "refund_reserve_units": refund_reserve_units}
    proposal = native_sdk.proposal(ledger, seller, ACTION, data)
    native_sdk.simulate(ledger, ledger.transaction("compute", seller, proposal["payload"]))
    return proposal


def inspect(ledger, purchase):
    """Read the certified allocation after the original purchase receipt has aged out."""
    _enabled(ledger)
    job = ledger.state["compute"]["jobs"].get(job_id(purchase))
    if not job or "capital" not in job:
        raise LedgerError("no certified capital allocation for this purchase")
    return {"purchase": purchase, "job": job_id(purchase), "status": job["status"], "sponsor": job["sponsor"],
            "escrow_units": str(job["escrow"]), "basis": job["capital"], **accounting(job["capital"], job["amount"])}
