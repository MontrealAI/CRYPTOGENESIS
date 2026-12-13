"""Stress an independently pinned SOV founding budget without changing its approval."""

from argparse import ArgumentParser
from collections import Counter
from hmac import compare_digest
from pathlib import Path
import sys

if __package__ is None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cryptogenesis import codec, financial_gate, sov_constitution, wallet
from cryptogenesis.ledger import Ledger, _identifier, _integer, _object
from cryptogenesis.research_storage import read_bounded
from scripts.check_genesis_ownership import require_commitment


SCENARIOS = "sovereign.validator-security-scenarios.v1"
REPORT = "sovereign.validator-security-stress-review.v1"
BASIS = 10_000
BASE = {"fees_bps": BASIS, "cost_bps": BASIS, "purchasing_power_bps": BASIS, "unavailable": [], "delayed": []}
BUILT_IN = {
    "reviewed-base": BASE,
    "zero-fee-demand": BASE | {"fees_bps": 0},
    "zero-native-purchasing-power": BASE | {"purchasing_power_bps": 0},
}


def interval_result(interval, case, share_bps, seats, available):
    label = interval["interval"]
    on_time = available and label not in case["delayed"]
    fees = int(interval["gross_fee_floor_atoms"]) * case["fees_bps"] // BASIS if on_time else 0
    fee_floor = fees * share_bps // (BASIS * seats)
    capacity = case["purchasing_power_bps"]
    rows = {}
    for seat, row in interval["operators"].items():
        base_cost = int(row["routine_cost_atoms"]) + int(row["recovery_cost_atoms"])
        scaled = base_cost * case["cost_bps"]
        cost = (scaled + capacity - 1) // capacity if capacity else (None if scaled else 0)
        reserve = int(row["reserve_cap_atoms"]) if available else 0
        deficit = None if cost is None else max(0, cost - reserve - fee_floor)
        rows[seat] = {"cost_atoms": None if cost is None else str(cost), "fee_floor_atoms": str(fee_floor),
                      "reserve_cap_atoms": str(reserve), "uncovered_atoms": None if deficit is None else str(deficit),
                      "native_coverage": cost is not None and deficit == 0}
    return {"interval": label, "gross_fee_floor_atoms": str(fees), "operators": rows,
            "native_coverage": all(entry["native_coverage"] for entry in rows.values())}


def concentration(references, seats, label):
    if references is None:
        return None
    references = _object(references, seats, label)
    known = Counter()
    unknown = 0
    for value in references.values():
        if value is None:
            unknown += 1
        else:
            require_commitment(value, label)
            known[value] += 1
    return known, unknown


def concentration_bounds(concentration):
    """Bound the largest possible group without treating unknown seats as independent."""
    known, unknown = concentration
    lower = max(known.values(), default=1 if unknown else 0)
    upper = max(known.values(), default=0) + unknown
    return lower, upper


def threshold_exposure(lower, upper, threshold):
    if lower >= threshold:
        return True
    if upper < threshold:
        return False
    return None


def summarize(genesis, budget, quorum, scenarios):
    _object(scenarios, {"schema", "admin_groups", "payee_groups", "cases"}, "validator stress scenarios")
    if scenarios["schema"] != SCENARIOS:
        raise ValueError("unsupported validator stress scenarios")
    seats = set(genesis["validators"])
    intervals = [*budget["transition"], budget["steady_state"]]
    names = {interval["interval"] for interval in intervals}
    share = genesis["validator_economics"]["share_bps"]
    cases = _object(scenarios["cases"], label="reviewed stress cases")
    if set(cases) & set(BUILT_IN):
        raise ValueError("built-in stress controls cannot be overridden")
    grouped = None
    administration = concentration(scenarios["admin_groups"], seats, "reviewed administrator group")
    if administration is not None:
        known, unknown = administration
        lower, upper = concentration_bounds(administration)
        overlap = max(0, 2 * quorum - len(seats))
        grouped = {"distinct_administrators": None if unknown else len(known),
                   "largest_group_seats": None if unknown else lower,
                   "one_group_can_reach_quorum": threshold_exposure(lower, upper, quorum),
                   "loss_of_largest_group_blocks_quorum": threshold_exposure(lower, upper, len(seats) - quorum + 1),
                   "minimum_quorum_intersection": overlap,
                   "one_group_can_cover_minimum_quorum_intersection": threshold_exposure(lower, upper, overlap)}
        if unknown:
            grouped.update(unassigned_seats=unknown, largest_group_seats_lower=lower,
                           largest_group_seats_upper=upper)
    payees = concentration(scenarios["payee_groups"], seats, "reviewed payee group")
    payout = None
    if payees is not None:
        known, unknown = payees
        lower, upper = concentration_bounds(payees)
        payout = {"distinct_beneficiaries": None if unknown else len(known),
                  "largest_group_seats": None if unknown else lower}
        if unknown:
            payout.update(unassigned_seats=unknown, largest_group_seats_lower=lower,
                          largest_group_seats_upper=upper)
    output = {}
    for name, case in (BUILT_IN | cases).items():
        _identifier(name, "stress case name")
        _object(case, BASE.keys(), "validator stress case")
        _integer(case["fees_bps"], 0, BASIS, "fee demand basis points")
        _integer(case["purchasing_power_bps"], 0, BASIS, "purchasing power basis points")
        _integer(case["cost_bps"], 1, label="cost basis points")
        for field, roster in (("unavailable", seats), ("delayed", names)):
            selected = case[field]
            if (type(selected) is not list or any(type(item) is not str or item not in roster for item in selected)
                    or len(set(selected)) != len(selected)):
                raise ValueError(f"stress case requires distinct known {field} references")
        active = len(seats) - len(case["unavailable"])
        available = active >= quorum
        results = [interval_result(interval, case, share, len(seats), available) for interval in intervals]
        output[name] = {"online_seats": active, "quorum_possible": available, "transition": results[:-1],
                        "steady_state": results[-1]}
    return {"schema": REPORT, "validator_seats": len(seats), "quorum": quorum, "administration": grouped,
            "payee_concentration": payout,
            "cases": output, "external_liquidity_verified": False, "financial_authority": False}


def verify(genesis, policy, raw_budget, scenarios, *, expected_chain, expected_budget):
    require_commitment(expected_chain, "independently retained native chain")
    require_commitment(expected_budget, "independently retained budget evidence")
    initial = Ledger(genesis)
    if (initial.chain_id != expected_chain or policy.get("schema") != financial_gate.DYNASTY_POLICY
            or financial_gate.policy_pin(policy) != genesis.get("financial_authority")):
        raise ValueError("founding authority or chain differs from the reviewed native package")
    if not compare_digest(financial_gate.document_commitment(raw_budget), expected_budget):
        raise ValueError("security budget differs from the exact independently reviewed bytes")
    monetary = policy["monetary_terms"]
    reserve = sov_constitution.verify_terms(genesis, monetary, monetary["document"])
    budget = codec.loads(raw_budget)
    sov_constitution.verify_budget(genesis, expected_chain, budget, reserve)
    report = summarize(genesis, budget, initial.quorum, scenarios)
    return {**report, "chain_id": expected_chain, "budget": expected_budget,
            "scenario_review": codec.digest(SCENARIOS, scenarios)}


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("genesis", type=Path)
    parser.add_argument("financial_policy", type=Path)
    parser.add_argument("security_budget", type=Path)
    parser.add_argument("scenarios", type=Path)
    parser.add_argument("--expected-chain", required=True)
    parser.add_argument("--expected-budget", required=True)
    options = parser.parse_args(argv)
    try:
        report = verify(wallet.read_json(options.genesis), wallet.read_json(options.financial_policy),
                        read_bounded(options.security_budget, codec.MAX_BYTES), wallet.read_json(options.scenarios),
                        expected_chain=options.expected_chain, expected_budget=options.expected_budget)
    except (OSError, TypeError, ValueError, KeyError, AttributeError, OverflowError):
        parser.exit(2, "Validator economics review did not verify. Inspect the protected inputs locally.\n")
    print(codec.canonical(report).decode())


if __name__ == "__main__":
    main()
