"""Enforce the monetary and validator security evidence for the SOV founding authority."""

from copy import deepcopy
from hmac import compare_digest
import re

from .ledger import LedgerError, _identifier, _integer, _object


TERMS = "sovereign.sov-monetary-constitution.v1"
BUDGET = "sovereign.sov-validator-security-budget.v1"
BUDGET_FILE = "validator-security-budget.json"
ROSTER_BUDGET = "sovereign.sov-validator-roster-budget.v2"
OPENING_ATOMS = 10**18
DECIMALS = 9
ALLOCATION_BPS = (("frontier-reserve", 5_000), ("network-security", 2_000), ("ecosystem", 1_500),
                  ("treasury", 978), ("founder", 522))
EVIDENCE = {"operator-costs", "fee-floor", "reserve-custody"}
_ATOMS = re.compile(r"0|[1-9][0-9]*")
_COMMITMENT = re.compile(r"[0-9a-f]{96}:[0-9a-f]{96}")


def verify_terms(genesis, terms, retained_constitution):
    """Match the pinned constitutional document and the exact initial native balances."""
    _object(terms, {"schema", "document", "allocation_accounts"}, "SOV monetary terms")
    if terms["schema"] != TERMS or genesis.get("native_asset") != {"symbol": "SOV", "decimals": DECIMALS}:
        raise LedgerError("constitutional funding requires the canonical SOV denomination")
    if (type(terms["document"]) is not str or not _COMMITMENT.fullmatch(terms["document"])
            or not compare_digest(terms["document"], retained_constitution)):
        raise LedgerError("retained constitution differs from the genesis-pinned monetary terms")

    allocations = _object(terms["allocation_accounts"], {name for name, _ in ALLOCATION_BPS},
                          "constitutional allocation accounts")
    names = {_identifier(name, "constitutional allocation account") for name in allocations.values()}
    expected = {allocations[name]: OPENING_ATOMS * bps // 10_000 for name, bps in ALLOCATION_BPS}
    balances = {name: account["balance"] for name, account in genesis["accounts"].items() if account["balance"]}
    if len(names) != len(ALLOCATION_BPS) or balances != expected:
        raise LedgerError("financial genesis balances differ from the exact constitutional allocations")

    payees = set(genesis["validator_economics"]["payees"].values())
    collector = genesis["native_fees"]["collector"]
    if names & (payees | {collector}):
        raise LedgerError("founding fee and validator payout accounts must be separate from allocation custody")
    return expected[allocations["network-security"]]


def _atoms(value):
    if type(value) is not str or not _ATOMS.fullmatch(value):
        raise LedgerError("security budget amounts require canonical nonnegative decimal atoms")
    return int(value)


def _interval(document, validators, share_bps, *, fee_only):
    _object(document, {"interval", "gross_fee_floor_atoms", "operators"}, "validator budget interval")
    name = _identifier(document["interval"], "budget interval")
    fees = _atoms(document["gross_fee_floor_atoms"])
    # The ledger carries fractional shares and rotates remainder atoms among seats.
    # This lower bound holds for every starting cursor and fractional remainder.
    per_seat = (fees * share_bps) // (10_000 * len(validators))
    operators = _object(document["operators"], validators, "validator budget roster")
    approved_draw = 0
    for operator, row in operators.items():
        _object(row, {"routine_cost_atoms", "recovery_cost_atoms", "reserve_cap_atoms"}, "validator operating budget")
        cost = _atoms(row["routine_cost_atoms"]) + _atoms(row["recovery_cost_atoms"])
        cap = _atoms(row["reserve_cap_atoms"])
        if fee_only and cap:
            raise LedgerError("steady-state validator operation must be funded by fees")
        if cost > per_seat + cap:
            raise LedgerError(f"uncovered validator operating cost for {operator} in {name}")
        approved_draw += cap
    return name, approved_draw


def _budget_evidence(document, chain_id, schema):
    if document["schema"] != schema or document["chain_id"] != chain_id:
        raise LedgerError("validator security budget differs from the pinned SOV chain")
    refs = _object(document["evidence"], EVIDENCE, "reviewed validator budget evidence")
    if any(type(value) is not str or not _COMMITMENT.fullmatch(value) for value in refs.values()):
        raise LedgerError("validator security budget needs exact commitments to the reviewed inputs")

    intervals = document["transition"]
    if type(intervals) is not list:
        raise LedgerError("validator security budget needs ordered transition intervals")
    return intervals


def verify_budget(genesis, chain_id, document, reserve_atoms):
    """Check finite transition support and fee-only coverage against the actual genesis policy."""
    _object(document, {"schema", "chain_id", "evidence", "transition", "steady_state"}, "SOV security budget")
    intervals = _budget_evidence(document, chain_id, BUDGET)
    validators = set(genesis["validators"])
    share = genesis["validator_economics"]["share_bps"]
    steady, _ = _interval(document["steady_state"], validators, share, fee_only=True)
    names = {steady}
    remaining = _integer(reserve_atoms, label="opening network security reserve")
    for interval in intervals:
        name, draw = _interval(interval, validators, share, fee_only=False)
        if name in names:
            raise LedgerError("validator budget interval names must be distinct")
        if draw > remaining:
            raise LedgerError("transition funding exceeds the finite opening network security reserve")
        names.add(name)
        remaining -= draw


def verify_roster_budget(genesis, chain_id, state, next_payees, document, *, height):
    """Check a next-roster budget without authorizing payment."""
    verified_roster_payments(genesis, chain_id, state, next_payees, document, height=height)


def verified_roster_payments(genesis, chain_id, state, next_payees, document, *, height):
    """Return the payment schedule after validating its fee-inclusive coverage.

    Each positive operator cap projects one transfer of that principal on its interval's payment height.
    """
    from . import founder_authority, reserve_mandates, roster_funding

    _object(document, {"schema", "chain_id", "evidence", "transition", "steady_state", "reserve_mandate"},
            "post-transition SOV security budget")
    intervals = _budget_evidence(document, chain_id, ROSTER_BUDGET)
    share = genesis["validator_economics"]["share_bps"]
    validators = set(next_payees)
    if not validators:
        raise LedgerError("a next-roster budget needs active validators")
    steady, _ = _interval(document["steady_state"], validators, share, fee_only=True)
    names = {steady}
    payments = []
    latest_payment = _integer(height, 1, label="certified roster transition height")
    for interval in intervals:
        _object(interval, {"interval", "gross_fee_floor_atoms", "operators", "payment_height"},
                "post-transition validator budget interval")
        budget = {key: interval[key] for key in ("interval", "gross_fee_floor_atoms", "operators")}
        name, draw = _interval(budget, validators, share, fee_only=False)
        if name in names:
            raise LedgerError("validator budget interval names must be distinct")
        names.add(name)
        if draw:
            latest_payment = _integer(interval["payment_height"], latest_payment + 1,
                                      label="reserve support payment height")
            for seat, row in interval["operators"].items():
                amount = _atoms(row["reserve_cap_atoms"])
                if amount:
                    payments.append((latest_payment, next_payees[seat], amount))
        elif interval["payment_height"] is not None:
            raise LedgerError("a fee-only transition interval cannot schedule a reserve payment")

    reference = document["reserve_mandate"]
    if not payments:
        if reference is not None:
            raise LedgerError("a fee-only roster budget cannot commit a reserve mandate")
        return payments
    authority = state.get(founder_authority.FIELD, {})
    bindings = genesis.get(founder_authority.FIELD, {}).get("allocation_accounts", {})
    reserve = bindings.get("network-security")
    mandate = deepcopy(authority.get(reserve_mandates.FIELD, {}).get(reserve))
    if mandate is None or reference != mandate["id"]:
        raise LedgerError("reserve support requires the current Network Security mandate")
    initial_spend = mandate["spent_atoms"]
    fee = genesis["native_fees"]["transfer"]
    schedule = roster_funding.committed_payments(state.get(roster_funding.FIELD, {}), height)
    schedule.extend((payment_height, payee, amount, fee) for payment_height, payee, amount in payments)
    for payment_height, payee, amount, payment_fee in schedule:
        body = {"kind": "transfer", "actor": reserve, "payload": {
            "to": payee, "amount": amount, "fee": payment_fee, reserve_mandates.PAYMENT_FIELD: reference,
        }}
        effect = founder_authority._effect(body, reserve_profile=True)
        if authority["suspended"] or founder_authority._effect_id(effect) in authority["vetoes"]:
            raise LedgerError("reserve support requires a recipient without an active Founder veto or suspension")
        reserve_mandates.charge(mandate, body, payment_height)
    if mandate["spent_atoms"] - initial_spend > state["accounts"][reserve]["balance"]:
        raise LedgerError("reserve support exceeds the current Network Security balance")
    return payments
