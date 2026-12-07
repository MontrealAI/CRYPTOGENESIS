"""Reconcile operator stress scenarios against a fixed SOV security reserve."""

from argparse import ArgumentParser
from pathlib import Path

from cryptogenesis.codec import canonical, loads
from cryptogenesis.ledger import _identifier, _object


SCHEMA = "sovereign.security-budget.v1"
OPENING_SUPPLY_ATOMS = 1_000_000_000 * 10**9


def atoms(value):
    if (type(value) is not str or not value.isascii() or not value.isdecimal()
            or (len(value) > 1 and value.startswith("0"))):
        raise ValueError("use canonical nonnegative decimal atom strings")
    return int(value)


def operator_budget(row):
    _object(row, {"operator", "fee_credit_atoms", "routine_cost_atoms", "recovery_cost_atoms",
                  "reserve_limit_atoms"}, "operator budget")
    operator = _identifier(row["operator"], "budget operator")
    fees = atoms(row["fee_credit_atoms"])
    cost = atoms(row["routine_cost_atoms"]) + atoms(row["recovery_cost_atoms"])
    reserve_limit = atoms(row["reserve_limit_atoms"])
    gap = max(cost - fees, 0)
    return operator, fees, cost, gap, min(gap, reserve_limit)


def interval_budget(document, reserve):
    _object(document, {"interval", "operators"}, "budget interval")
    interval = _identifier(document["interval"], "budget interval name")
    operators = document["operators"]
    if type(operators) is not list or not operators:
        raise ValueError("a budget interval requires named operator inputs")
    budget = [operator_budget(row) for row in operators]
    if len({entry[0] for entry in budget}) != len(budget):
        raise ValueError("an operator occurs more than once in the interval")
    total_gap = sum(entry[3] for entry in budget)
    total_draw = sum(entry[4] for entry in budget)
    projected_draw = min(reserve, total_draw)
    remaining = reserve - projected_draw
    rows = []
    for operator, fees, cost, gap, draw in budget:
        lower = min(draw, max(0, projected_draw - (total_draw - draw)))
        upper = min(draw, projected_draw)
        rows.append({
            "operator": operator,
            "fee_credit_atoms": str(fees),
            "total_cost_atoms": str(cost),
            "fee_only_shortfall_atoms": str(gap),
            "reserve_support_at_maximum_draw_atoms": {"minimum": str(lower), "maximum": str(upper)},
        })
    result = {
        "interval": interval,
        "fees_cover_all_operators": total_gap == 0,
        "fee_only_shortfall_atoms": str(total_gap),
        "eligible_reserve_draw_atoms": str(total_draw),
        "maximum_reserve_draw_atoms": str(projected_draw),
        "minimum_uncovered_cost_atoms": str(total_gap - projected_draw),
        "remaining_reserve_at_maximum_draw_atoms": str(remaining),
        "operators": rows,
    }
    return result, remaining


def evaluate(document):
    """Compute budget bounds while retaining the supplied evidence references."""
    _object(document, {"schema", "scenario", "evidence_refs", "opening_reserve_atoms", "intervals"},
            "security-budget scenario")
    if document["schema"] != SCHEMA:
        raise ValueError("unknown security-budget scenario format")
    scenario = _identifier(document["scenario"], "budget scenario name")
    references = document["evidence_refs"]
    if (type(references) is not list or not references
            or any(type(item) is not str or not item.strip() for item in references)):
        raise ValueError("name the fee, cost and reserve inputs")
    opening = atoms(document["opening_reserve_atoms"])
    if opening > OPENING_SUPPLY_ATOMS:
        raise ValueError("security reserve exceeds the proposed opening supply")
    intervals = document["intervals"]
    if type(intervals) is not list or not intervals:
        raise ValueError("supply ordered budget intervals")
    results, remaining = [], opening
    for interval in intervals:
        result, remaining = interval_budget(interval, remaining)
        results.append(result)
    if len({row["interval"] for row in results}) != len(results):
        raise ValueError("budget interval names must be distinct")
    return {
        "schema": "sovereign.security-budget-result.v1",
        "scenario": scenario,
        "input_evidence_refs": references,
        "opening_supply_atoms": str(OPENING_SUPPLY_ATOMS),
        "opening_reserve_atoms": str(opening),
        "ending_reserve_at_maximum_draw_atoms": str(remaining),
        "total_minimum_uncovered_cost_atoms": str(sum(int(row["minimum_uncovered_cost_atoms"])
                                                     for row in results)),
        "intervals": results,
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("scenario", type=Path)
    path = parser.parse_args().scenario
    try:
        result = evaluate(loads(path.read_bytes()))
    except (OSError, TypeError, ValueError) as exc:
        parser.exit(2, f"{exc}\n")
    print(canonical(result).decode())


if __name__ == "__main__":
    main()
