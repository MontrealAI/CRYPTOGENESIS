"""Replay the registered reference, freeze calibration, and score separate confirmation cases."""

from fractions import Fraction
from hashlib import sha256
from importlib.resources import files
from itertools import product
from math import isqrt

from cryptogenesis.codec import loads

from .model import Case, FAMILIES, SEATS, SOURCE, Signal, assess, fee_credits, frontier, minimum_proof_reward
from .settlement import settle, synthetic_events


PACKAGE = files("qualification.tokenogenesis")
REPLAY_CASE = "cost-of-entry"
REPLAY_FAMILY = "retainer_and_proof"


def sha(data):
    return sha256(data).hexdigest()


def cases(name):
    raw = PACKAGE.joinpath(name).read_bytes()
    rows = loads(raw)
    if type(rows) is not list or not rows or len(rows) > 100:
        raise ValueError("expected a bounded scenario array")
    parsed = [Case.read(row) for row in rows]
    if len({case.name for case in parsed}) != len(parsed):
        raise ValueError("scenario names must be unique within a split")
    return parsed, sha(raw)


def reference():
    """Compare exact algebra with an independent budget-bounded brute-force search."""
    total = feasible = unidentified = checks = 0
    for cost, honest, shirk, budget in product((100, 120, 150), (50, 70, 85, 95), (0, 10, 30, 50), (400, 600, 900)):
        analytical = minimum_proof_reward(cost, Signal(honest, shirk))
        if analytical is not None and len(SEATS) * analytical > budget:
            analytical = None
        brute = next((r for r in range(budget // len(SEATS) + 1) if (honest - shirk) * r > 100 * cost), None)
        if analytical != brute:
            raise ValueError("the issue reference disagrees with brute-force search")
        total += 1
        checks += 1
        if brute is None:
            unidentified += honest <= shirk
        else:
            if not (len(SEATS) * brute <= budget and (honest - shirk) * brute > 100 * cost
                    and (honest - shirk) * (brute - 1) <= 100 * cost):
                raise ValueError("reference minimality or reservation failed")
            feasible += 1
            checks += 3
    if (total, feasible, unidentified, checks) != (144, 31, 9, 237):
        raise ValueError("the reproduced counts differ from the issue reference")
    reward = minimum_proof_reward(120, Signal(95, 10))
    return {"scenarios": total, "feasible": feasible, "infeasible": total - feasible,
            "uninformative_checker": unidentified, "checks": checks,
            "issue_example": {"reward": reward, "liability": len(SEATS) * reward,
                              "strict_incentive_margin_hundredths": 85 * reward - 12_000}}


def run_case(case, *, stress):
    fees = fee_credits(case)
    outcomes = [assess(case, family, stress=stress, fees=fees) for family in FAMILIES]
    retained = frontier(outcomes)
    return {"scenario": case.name, "budget": case.budget, "stipulated_fee_credits": fees, "alternatives": outcomes,
            "nondominated": retained, "provision": "COMPARE" if retained else "ABSTAIN"}


def freeze():
    calibration, input_digest = cases("calibration.json")
    return {"schema": "sovereign.tokenogenesis.availability-freeze.v1", "rc12_fee_source": SOURCE,
        "calibration_sha256": input_digest,
        "implementation_sha256": {name: sha(PACKAGE.joinpath(name).read_bytes())
                                   for name in ("model.py", "settlement.py", "study.py")},
        "families": list(FAMILIES), "tie_rule": "retain Pareto ties; defer service when every arm fails",
        "acceptance": ["fund worst-case liability", "strict service over shirking", "voluntary participation",
                       "no profitable declared deviation", "separate recorded controllers", "positive complete-cost surplus"],
        "readback_fixture": {"case": REPLAY_CASE, "family": REPLAY_FAMILY,
                             "decisions": ["accept", "appeal-accept", "reject", "accept"]},
        "authority": "simulation-only", "calibration": [run_case(case, stress=False) for case in calibration]}


def confirmation(frozen):
    if frozen != freeze():
        raise ValueError("qualification requires exactly the registered calibration and criteria")
    holdout, held_digest = cases("confirmation.json")
    if {case.name for case in holdout}.intersection(row["scenario"] for row in frozen["calibration"]):
        raise ValueError("qualification scenarios must be separate from calibration")
    return holdout, held_digest


def rebound():
    """Exact ratios under stipulated fixed prices and output elasticity; no money conversion."""
    rows = []
    for gain in (1, 4, 16, 100, 10_000, 1_000_000):
        for elasticity, demand in (("0", 1), ("1/2", isqrt(gain)), ("1", gain)):
            rows.append({"productivity": gain, "elasticity": elasticity, "accepted_outcomes": str(demand),
                         "per_operation_fee_flow_factor": str(Fraction(demand, gain)),
                         "per_outcome_fee_flow_factor": str(demand)})
    return rows


def qualification(frozen):
    holdout, held_digest = confirmation(frozen)
    rows = [run_case(case, stress=True) for case in holdout]
    if not any(row["provision"] == "ABSTAIN" for row in rows):
        raise ValueError("confirmation must include a tested non-entry outcome")
    counts = {family: sum(any(x["family"] == family and x["status"] == "PASS" for x in row["alternatives"])
                           for row in rows) for family in FAMILIES}
    return {"schema": "sovereign.tokenogenesis.availability-confirmation.v1", "rc12_fee_source": SOURCE,
        "confirmation_sha256": held_digest, "reference": reference(), "case_count": len(rows),
        "family_pass_counts": counts, "decline_count": sum(x["provision"] == "ABSTAIN" for x in rows),
        "scenarios": rows, "abundance_fixed_price_factors": rebound(),
        "value_scales": {"hypothetical_capitalized_value": "1000000000000000",
                         "hypothetical_annual_output": "1000000000000000000", "monetary_conversion": "not assumed"},
        "evidence": {"simulation": "PASS", "checker_calibration_on_observed_service": "NOT RUN",
                     "public_testnet": "NOT RUN", "policy_activation": "ABSTAIN", "external_revenue_measured": False}}


def settlement_fixture(frozen):
    holdout, _ = confirmation(frozen)
    plan = frozen["readback_fixture"]
    case = next(case for case in holdout if case.name == plan["case"])
    family = plan["family"]
    if family not in run_case(case, stress=True)["nondominated"]:
        raise ValueError("the preregistered replay fixture failed confirmation")
    events = synthetic_events(case, plan["decisions"])
    events.append(dict(events[-1]))
    return case, family, events, settle(case, family, events)
