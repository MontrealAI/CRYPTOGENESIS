"""Explicit dual-authority treasury for the opt-in valueless SOV history."""

from .custody import _commitment
from .ledger import LedgerError, SUSTAINED_ROUND_PROFILE, _identifier, _integer, _object


FIELD = "omega_treasury"
SCHEMA = "sov.valueless-treasury.v1"
KIND = "treasury_disbursement"
BUDGET = "budget_disbursement"
CUSTODY_OPERATIONS = {"rotate", "recover", "set_recovery", "clear_recovery"}


def configure(genesis, state):
    mandate = _object(genesis[FIELD], {"schema", "account"}, "treasury constitution")
    name = _identifier(mandate["account"], "treasury account")
    if (mandate["schema"] != SCHEMA or "financial_authority" in genesis
            or genesis.get("round_protocol") != SUSTAINED_ROUND_PROFILE
            or "native_asset" not in genesis):
        raise LedgerError("treasury requires the explicit valueless native SOV profile")
    if (name not in state["accounts"] or name in state.get("validator_payees", {}).values()
            or name == _object(genesis.get("omega_reserve", {}), label="reserve constitution").get("account")):
        raise LedgerError("treasury requires a distinct enrolled account")


def budgets(genesis):
    civil = genesis.get("monetary_constitution")
    return {} if civil is None else civil["budgets"]


def source_account(genesis, kind, payload):
    if kind == BUDGET:
        role = _identifier(payload.get("budget"), "budget designation")
        account = budgets(genesis).get(role)
        if account is None:
            raise LedgerError("this genesis has no such governed program budget")
        return account
    return genesis[FIELD]["account"]


def requirements(ledger, state, payload, kind=KIND):
    mandate = ledger._genesis.get(FIELD)
    if mandate is None:
        raise LedgerError("genesis did not authorize treasury disbursements")
    fields = {"recipient", "amount", "purpose"}
    if kind == BUDGET:
        fields.add("budget")
    if kind == BUDGET or "monetary_constitution" in ledger._genesis:
        fields.add("parent")
        if payload.get("parent") != ledger.tip:
            raise LedgerError("governed disbursement must bind the current certified parent")
    _object(payload, fields, "treasury disbursement")
    recipient = _identifier(payload["recipient"], "treasury recipient")
    amount = _integer(payload["amount"], 1, label="treasury amount")
    _commitment(payload["purpose"], "treasury purpose")
    name = source_account(ledger._genesis, kind, payload)
    from .monetary_constitution import allocated_roles
    civil = ledger._genesis.get("monetary_constitution")
    if kind == BUDGET and (recipient in allocated_roles(ledger._genesis) or recipient in civil["time_attestors"]):
        raise LedgerError("budget recipient must be distinct from allocation and time authorities")
    if (recipient not in state["accounts"] or recipient == name
            or recipient == ledger._genesis.get("omega_reserve", {}).get("account")
            or not ledger._account_ready(state["accounts"][recipient], set(state["retired_families"]))):
        raise LedgerError("treasury recipient must be a distinct spendable account")
    if amount > state["accounts"][name]["balance"]:
        raise LedgerError("insufficient treasury balance")
    return state["accounts"][name]["policy"]


def enforce(name, previous_balance, state, body, *, spending):
    # Compare each individual state transition, including future application paths.
    # The only actor-led intents the treasury can originate maintain its keys.
    if body["actor"] == name and body["kind"] not in CUSTODY_OPERATIONS:
        raise LedgerError("treasury funds require a governed disbursement")
    balance = state["accounts"][name]["balance"]
    if spending:
        if balance != previous_balance - body["payload"]["amount"]:
            raise LedgerError("treasury disbursement does not match its signed amount")
    elif balance < previous_balance:
        raise LedgerError("unauthorized treasury debit")
