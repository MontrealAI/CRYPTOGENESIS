"""Check the protected economic evidence for a proposed FRONTIER Reserve award."""

from argparse import ArgumentParser
from copy import deepcopy
from hmac import compare_digest
from pathlib import Path
import re
import sys
from time import time

if __package__ is None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cryptogenesis import codec, reserve_mandates, wallet
from cryptogenesis.ledger import _identifier, _integer, _object
from scripts.check_genesis_ownership import check_shared_funding, external_currency, require_commitment, review_date


PLAN = "sovereign.frontier-reserve-capture-plan.v1"
PORTFOLIO = "sovereign.frontier-reserve-capture-portfolio.v1"
RESULT = "sovereign.frontier-reserve-capture-result.v1"
RECEIPT = "sovereign.frontier-reserve-capture-review.v1"
ROLE = "frontier-reserve"
ECONOMIC_EVIDENCE = {"baseline", "criteria", "method", "valuation_method", "rights", "disputes", "authority",
                     "conflict_review"}
PLAN_FIELDS = {
    "chain_id", "source", "mandate", "reserve", "recipient", "payer", "beneficiary", "agreement", "award",
    "class", "parent", "reused_asset", "currency", "cap_atoms", "cap_external_minor", "cap_cost_minor",
    "hurdle_minor", "approved_at", "work_after", "valid_until", "evidence", "finance", "reviewer", "recipient_owner",
}
BOOK_FIELDS = {"checkpoint", "observed_at", "valid_until", "mandate", "reserve_balance_atoms", "minimum_fee_atoms",
               "history", "funding_sources", "funding"}
RESULT_FIELDS = {"plan", "portfolio", "acceptance", "reviewer", "finance", "benefit", "retained_asset", "rights",
                 "costs", "valuation", "amount_atoms", "fee_atoms", "work_started_at", "accepted_at", "reviewed_at",
                 "valid_until"}


def pinned(record, fields, schema, expected):
    _object(record, fields | {"schema"}, schema)
    require_commitment(expected, f"independently retained {schema}")
    if record["schema"] != schema or not compare_digest(codec.digest(schema, record), expected):
        raise ValueError(f"{schema} differs from the independently retained commitment")


def commitments(record, fields):
    for field in fields:
        require_commitment(record[field], field)


def financial_positions(finance):
    _object(finance, {"assessment", "disposition", "positions"}, "independent financial review")
    require_commitment(finance["assessment"], "independent financial assessment")
    positions = _object(finance["positions"], label="reviewed liable positions")
    expected = "covered-material-liabilities" if positions else "no-material-liability"
    if finance["disposition"] != expected:
        raise ValueError("liability positions differ from the independent financial disposition")
    for ref, position in positions.items():
        require_commitment(ref, "reviewed liability position")
        _object(position, {"payer", "currency", "due_on", "due_minor"}, "liability in financial assessment")
        require_commitment(position["payer"], "reviewed liable party")
        external_currency(position["currency"])
        review_date(position["due_on"], "assessed liability due date")
        _integer(position["due_minor"], 1, label="assessed material liability")
    return positions


def check_funding(positions, portfolio):
    funding = portfolio["funding"]
    if type(funding) is not list:
        raise ValueError("shared funding requires the complete reviewed position list")
    check_shared_funding(funding, portfolio["funding_sources"])
    by_evidence = {row["evidence"]: row for row in funding}
    if len(by_evidence) != len(funding):
        raise ValueError("globally reviewed funding positions require distinct evidence")
    for ref, position in positions.items():
        funded = by_evidence.get(ref)
        if funded is None or any(value != funded[key] for key, value in position.items()):
            raise ValueError("approved liquidity does not match the assessed party, amount or due date")


def check_plan(plan, portfolio, *, plan_pin, portfolio_pin, now, prospective=True):
    pinned(plan, PLAN_FIELDS, PLAN, plan_pin)
    pinned(portfolio, BOOK_FIELDS, PORTFOLIO, portfolio_pin)
    if plan["class"] not in ("FC-C", "FC-S"):
        raise ValueError("only realized Capture or Successor outcomes qualify for this reserve reward")
    commitments(plan, ("chain_id", "mandate", "payer", "beneficiary", "agreement", "award", "reviewer",
                       "recipient_owner"))
    if plan["reviewer"] in (plan["payer"], plan["beneficiary"], plan["recipient_owner"]):
        raise ValueError("the reviewer must be a distinct accountable party")
    if type(plan["source"]) is not str or not re.fullmatch(r"[0-9a-f]{40}", plan["source"]):
        raise ValueError("use the exact reviewed source")
    reserve = _identifier(plan["reserve"], "reserve account")
    recipient = _identifier(plan["recipient"], "award recipient account")
    if reserve == recipient:
        raise ValueError("the reserve cannot be its own award recipient")
    external_currency(plan["currency"])
    for field in ("cap_atoms", "cap_external_minor"):
        _integer(plan[field], 1, label=field)
    for field in ("cap_cost_minor", "hurdle_minor"):
        _integer(plan[field], label=field)
    approved = _integer(plan["approved_at"], 1, label="prospective decision time")
    start = _integer(plan["work_after"], approved + 1, label="earliest work time")
    expires = _integer(plan["valid_until"], start + 1, label="prospective award expiry")
    _integer(now, approved, expires - 1, "prospective decision is outside its window")
    evidence = _object(plan["evidence"], ECONOMIC_EVIDENCE, "prospective review evidence")
    commitments(evidence, ECONOMIC_EVIDENCE)

    head = _object(portfolio["checkpoint"], {"chain_id", "height", "block_id", "state_root"}, "retained checkpoint")
    commitments(head, ("chain_id", "block_id", "state_root"))
    if head["chain_id"] != plan["chain_id"]:
        raise ValueError("portfolio belongs to a different native chain")
    height = _integer(head["height"], 1, label="certified checkpoint height")
    observed = _integer(portfolio["observed_at"], 1, now, "portfolio observation time")
    _integer(portfolio["valid_until"], now + 1, label="portfolio has expired")
    mandate = _object(portfolio["mandate"], {"role", "account", "version", "terms", "id", "spent_atoms", "revoked"},
                      "witnessed native mandate")
    if (mandate["role"], mandate["account"], mandate["id"], mandate["revoked"]) != (ROLE, reserve, plan["mandate"], False) \
            or type(mandate["revoked"]) is not bool:
        raise ValueError("the exact FRONTIER mandate is unavailable or revoked")
    _identifier(mandate["account"], "witnessed reserve account")
    _integer(mandate["version"], 1, label="witnessed mandate version")
    terms = _object(mandate["terms"], reserve_mandates.TERMS, "witnessed reserve terms")
    require_commitment(terms["purpose"], "reserve purpose")
    definition = {field: mandate[field] for field in ("role", "account", "version", "terms")}
    if codec.digest("sovereign-native-reserve-mandate-v1", definition) != mandate["id"]:
        raise ValueError("witnessed mandate identifier differs from its terms")
    limit = _integer(terms["total_atoms"], label="native mandate limit")
    individual = _integer(terms["per_payment_atoms"], 1, limit, "native per-payment limit")
    spent = _integer(mandate["spent_atoms"], 0, limit, "certified mandate usage")
    first = _integer(terms["from_height"], 1, label="certified mandate start")
    last = _integer(terms["through_height"], first, label="certified mandate expiry")
    names = terms["recipients"]
    if type(names) is not list or not names:
        raise ValueError("the native mandate requires named recipients")
    recipients = [_identifier(name, "native mandate recipient") for name in names]
    balance = _integer(portfolio["reserve_balance_atoms"], label="witnessed reserve balance")
    minimum_fee = _integer(portfolio["minimum_fee_atoms"], label="current native fee floor")
    if (recipients != sorted(set(recipients)) or recipient not in recipients or reserve in recipients
            or not first <= height + 1 <= last):
        raise ValueError("the planned award is outside witnessed mandate recipients or height")
    positions = financial_positions(plan["finance"])
    if prospective:
        if not minimum_fee < plan["cap_atoms"] <= min(balance, individual, limit - spent):
            raise ValueError("the planned gross award is outside witnessed reserve capacity")
        check_funding(positions, portfolio)

    history = _object(portfolio["history"], label="retained awards across reserves")
    if plan["award"] in history:
        raise ValueError("the same award is already in the retained portfolio")
    history_fields = {"benefit", "benefit_evidence", "beneficiary", "retained_asset", "settlement"}
    previous_claims = {field: set() for field in ("benefit", "benefit_evidence", "settlement")}
    for award, previous in history.items():
        require_commitment(award, "retained award")
        _object(previous, history_fields, "retained awarded outcome")
        commitments(previous, history_fields)
        for field, used in previous_claims.items():
            if previous[field] in used:
                raise ValueError("retained award history reuses an outcome, evidence or settlement")
            used.add(previous[field])
    if plan["class"] == "FC-S":
        commitments(plan, ("parent", "reused_asset"))
        parent = history.get(plan["parent"])
        if parent is None or (parent["beneficiary"], parent["retained_asset"]) != (plan["beneficiary"], plan["reused_asset"]):
            raise ValueError("Successor requires a previously settled award and the beneficiary's retained capability")
    elif plan["parent"] is not None or plan["reused_asset"] is not None:
        raise ValueError("use the Successor policy for awards claiming incremental reuse benefit")
    return height, observed, previous_claims


def realized_benefit(plan, benefit, start, accepted, previous_claims):
    fields = {"kind", "id", "proof", "comparison", "beneficiary", "counterparty", "realized_at",
              "observed_minor", "baseline_minor"}
    _object(benefit, fields, "realized value evidence")
    commitments(benefit, ("id", "proof", "beneficiary"))
    comparison = _object(benefit["comparison"], {"baseline", "method", "evidence"}, "observed comparison")
    require_commitment(comparison["evidence"], "independent comparison evidence")
    if (comparison["baseline"], comparison["method"]) != (plan["evidence"]["baseline"], plan["evidence"]["method"]):
        raise ValueError("observed comparison differs from the prospective baseline or method")
    if benefit["beneficiary"] != plan["beneficiary"]:
        raise ValueError("reward requires realized value attributable to the named beneficiary")
    _integer(benefit["realized_at"], start, accepted, "benefit must be realized before acceptance")
    if benefit["id"] in previous_claims["benefit"] or benefit["proof"] in previous_claims["benefit_evidence"]:
        raise ValueError("the same benefit or evidence has already been rewarded")
    observed = _integer(benefit["observed_minor"], label="monetary outcome observed")
    baseline = _integer(benefit["baseline_minor"], label="reviewed comparable monetary outcome")
    if benefit["kind"] == "external-cash-collected":
        require_commitment(benefit["counterparty"], "independently reviewed external payer")
        if benefit["counterparty"] in (plan["payer"], plan["beneficiary"], plan["recipient_owner"]):
            raise ValueError("institutional circular cash does not qualify")
        return observed - baseline
    if benefit["kind"] == "internal-expense-avoided" and benefit["counterparty"] is None:
        return baseline - observed
    raise ValueError("reward needs collected external receipts or verified realized internal savings")


def verify(plan, portfolio, result, *, plan_pin, portfolio_pin, result_pin, now):
    """Return economic evidence only. Existing native consent remains required to spend."""
    height, observation, prior = check_plan(plan, portfolio, plan_pin=plan_pin, portfolio_pin=portfolio_pin,
                                           now=now, prospective=False)
    pinned(result, RESULT_FIELDS, RESULT, result_pin)
    commitments(result, ("acceptance", "retained_asset", "rights"))
    exact = plan_pin, portfolio_pin, plan["evidence"]["rights"], plan["reviewer"]
    if tuple(result[field] for field in ("plan", "portfolio", "rights", "reviewer")) != exact:
        raise ValueError("settlement differs from reviewed agreement, portfolio or retained rights")
    start = _integer(result["work_started_at"], plan["work_after"], now, "work began before prospective terms")
    reviewed = _integer(result["reviewed_at"], max(start, observation), now, "independent settlement review time")
    accepted = _integer(result["accepted_at"], start, reviewed, "independent outcome acceptance time")
    _integer(result["valid_until"], now + 1, plan["valid_until"], "settlement review validity")
    gross = realized_benefit(plan, result["benefit"], start, accepted, prior)

    check_funding(financial_positions(result["finance"]), portfolio)
    amount = _integer(result["amount_atoms"], 1, label="award principal")
    fee = _integer(result["fee_atoms"], portfolio["minimum_fee_atoms"], label="award network fee")
    debit = amount + fee
    if debit > plan["cap_atoms"]:
        raise ValueError("the reward plus its fee exceeds the prospective native ceiling")
    if debit > portfolio["reserve_balance_atoms"]:
        raise ValueError("the reward plus its fee exceeds the witnessed current reserve balance")
    reserve_mandates.charge(deepcopy(portfolio["mandate"]), {"kind": "transfer", "payload": {
        "to": plan["recipient"], "amount": amount, "fee": fee, reserve_mandates.PAYMENT_FIELD: plan["mandate"],
    }}, height + 1)

    valuation = _object(result["valuation"], {"method", "evidence", "currency", "priced_at", "valid_until", "minor", "atoms"},
                        "current reviewed SOV conversion")
    commitments(valuation, ("method", "evidence"))
    if valuation["currency"] != plan["currency"] or valuation["method"] != plan["evidence"]["valuation_method"]:
        raise ValueError("valuation differs from the prospective currency or method")
    _integer(valuation["priced_at"], start, reviewed, "valuation observation time")
    _integer(valuation["valid_until"], now + 1, label="valuation has expired")
    numerator = _integer(valuation["minor"], 1, label="supported external conversion value")
    denominator = _integer(valuation["atoms"], 1, label="conversion quantity in native atoms")
    price = (debit * numerator + denominator - 1) // denominator
    if price > plan["cap_external_minor"]:
        raise ValueError("defensible gross SOV cost exceeds the external-value ceiling")

    costs = _object(result["costs"], {"nonreward_minor", "incremental_minor", "evidence"}, "complete operating costs")
    require_commitment(costs["evidence"], "reviewed cost evidence")
    cost = sum(_integer(costs[key], label=key) for key in ("nonreward_minor", "incremental_minor"))
    net = gross - cost - price
    if cost > plan["cap_cost_minor"] or net <= plan["hurdle_minor"]:
        raise ValueError("complete costs exceed the budget or retained net value misses the prospective hurdle")
    return {"schema": RECEIPT, "plan": plan_pin, "portfolio": portfolio_pin, "result": result_pin,
            "award": plan["award"], "currency": plan["currency"], "realized_minor": gross, "other_cost_minor": cost,
            "reward_and_fee_minor": price, "retained_net_minor": net, "gross_debit_atoms": debit,
            "settlement_authorized": False}


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("portfolio", type=Path)
    parser.add_argument("--plan-pin", required=True)
    parser.add_argument("--portfolio-pin", required=True)
    parser.add_argument("--result", type=Path)
    parser.add_argument("--result-pin")
    options = parser.parse_args(argv)
    if (options.result is None) != (options.result_pin is None):
        parser.error("provide settlement evidence with its independently retained commitment")
    try:
        plan, portfolio = wallet.read_json(options.plan), wallet.read_json(options.portfolio)
        pins = {"plan_pin": options.plan_pin, "portfolio_pin": options.portfolio_pin, "now": int(time())}
        if options.result is None:
            check_plan(plan, portfolio, **pins)
            receipt = {"schema": RECEIPT, "plan": options.plan_pin, "portfolio": options.portfolio_pin,
                       "settlement_authorized": False}
        else:
            receipt = verify(plan, portfolio, wallet.read_json(options.result), result_pin=options.result_pin, **pins)
    except (OSError, TypeError, ValueError, KeyError, AttributeError, OverflowError):
        parser.exit(2, "FRONTIER Reserve review did not verify. Inspect the protected records locally.\n")
    print(codec.canonical(receipt).decode())


if __name__ == "__main__":
    main()
