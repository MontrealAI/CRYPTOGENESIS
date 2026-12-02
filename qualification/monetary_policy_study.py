"""Reproduce normalized fiscal and working-inventory sensitivities without opening a ledger."""
import argparse
import json
from fractions import Fraction
from pathlib import Path

from qualification import monetary_stress


def count(value, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError("expected a nonnegative whole count within model bounds")
    return value


def treasury(config, scenario):
    """Reserve one full award per approved claim. Settle in the following period."""
    periods = count(config["periods"], 1)
    opening = count(config["opening_cash"])
    cost = count(config["operating_cost_per_period"])
    award = count(config["award"], 1)
    receipts = count(scenario["service_per_period"])
    gift = count(scenario["gift_per_period"])
    frozen = count(scenario["unavailable_opening"])
    captured = scenario["admit_false_first"]
    if frozen > opening or type(captured) is not bool:
        raise ValueError("invalid custody or review assumption")
    available = opening - frozen
    arrears = operating_paid = unfunded_genuine = 0
    escrow = {"genuine": 0, "false": 0}
    paid = dict(escrow)
    checkpoints = []
    for period in range(1, periods + 1):
        for kind in escrow:
            paid[kind] += escrow[kind]
            escrow[kind] = 0
        available += receipts + gift
        arrears += cost
        settlement = min(available, arrears)
        arrears -= settlement
        available -= settlement
        operating_paid += settlement
        for kind in (("false", "genuine") if captured else ("genuine",)):
            if available >= award:
                available -= award
                escrow[kind] += award
            elif kind == "genuine":
                unfunded_genuine += 1
        total = opening + period * (receipts + gift)
        if total != available + frozen + sum(escrow.values()) + sum(paid.values()) + operating_paid:
            raise ArithmeticError("treasury custody and disbursements do not reconcile")
        checkpoints.append({"period": period, "cash": available, "unavailable": frozen,
                            "service_received": period * receipts, "gifts_received": period * gift,
                            "operating_paid": operating_paid, "operating_arrears": arrears,
                            "paid": paid.copy(), "escrow": escrow.copy(),
                            "genuine_requests_unfunded": unfunded_genuine})
    return checkpoints


def working_inventory(config):
    """Mean principal awaiting settlement, given the stated unit-days within the window."""
    days = count(config["window_days"], 1)
    units = count(config["completed_external_units"])
    rows = []
    for hold in config["holding_days"]:
        if count(hold) > days:
            raise ValueError("all stipulated unit-days must fit inside the window")
        for internal in config["unrelated_internal_turnover_units"]:
            rows.append({"holding_days": hold, "gross_transfers": units + count(internal),
                         "completed_external_units": units,
                         "average_prefunded_principal_units": str(Fraction(units * hold, days))})
    return rows


def run(inputs):
    if inputs["schema"] != "sov.public-policy-study-input.v1":
        raise ValueError("unknown study inputs")
    model = inputs["treasury"]
    return {"schema": "sov.public-policy-study-output.v1",
            "scope": "normalized hypothetical inputs only; no financial authority, market observation or recommended parameters",
            "security_and_contribution_stress": monetary_stress.run(),
            "treasury_checkpoints": {name: treasury(model, case) for name, case in model["cases"].items()},
            "working_inventory": working_inventory(inputs["working_inventory"])}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("--check", type=Path, help="compare the complete result with a retained JSON report")
    args = parser.parse_args(argv)
    report = run(json.loads(args.inputs.read_text()))
    if args.check:
        if report != json.loads(args.check.read_text()):
            parser.exit(1, "reproduced policy report differs from expected report\n")
        print("public monetary policy study reproduced")
    else:
        print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
