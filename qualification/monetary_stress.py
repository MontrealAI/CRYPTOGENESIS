"""Compare monetary funding rules in a normalized counterfactual economy."""

from dataclasses import asdict, dataclass, replace
from fractions import Fraction
import json


# These are scenario inputs in arbitrary model units. No function writes chain state.
PERIODS = 12
SECURITY_BUDGET = 300
CONTRIBUTION_BUDGET = 240
AWARD = 20
POLICIES = ("fees-only", "liquid-fixed-reserve", "scheduled-fixed-reserve",
            "capped-progressive-issuance", "fees-and-service-contract")


@dataclass(frozen=True)
class Scenario:
    name: str
    # Only independently funded validator fee credits after the fee split count here.
    external_fee_units: int = 50
    purchasing_power: Fraction = Fraction(2)
    operating_cost: int = 100
    contract_receipts: int = 30


def security(scenario, policy):
    if policy not in POLICIES:
        raise ValueError("unknown comparison policy")
    if min(scenario.external_fee_units, scenario.purchasing_power, scenario.operating_cost,
           scenario.contract_receipts) < 0:
        raise ValueError("economic inputs must be nonnegative")
    paid_units = 0
    first_gap = None
    total_gap = Fraction(0)
    for period in range(1, PERIODS + 1):
        fee_value = scenario.external_fee_units * scenario.purchasing_power
        contract = scenario.contract_receipts if policy == "fees-and-service-contract" else 0
        deficit = max(0, scenario.operating_cost - fee_value - contract)
        cumulative_allowance = 0
        if policy == "liquid-fixed-reserve":
            cumulative_allowance = SECURITY_BUDGET
        if policy in ("scheduled-fixed-reserve", "capped-progressive-issuance"):
            cumulative_allowance = SECURITY_BUDGET * period // PERIODS
        # Cover the gap with whole units, subject to funds/issuance vested through this period.
        draw = 0
        if scenario.purchasing_power and deficit:
            needed = Fraction(deficit) / scenario.purchasing_power
            required_units = -(-needed.numerator // needed.denominator)
            draw = min(required_units, cumulative_allowance - paid_units)
        paid_units += draw
        gap = max(0, deficit - draw * scenario.purchasing_power)
        if gap and first_gap is None:
            first_gap = period
        total_gap += gap
    return {"first_unfunded_period": first_gap, "unfunded_cost_points": str(total_gap),
            "released_security_units": paid_units,
            "newly_issued_units": paid_units if policy == "capped-progressive-issuance" else 0}


def contributions(*, false_awards_per_period=0, approving_domain_captured=False):
    """One genuine eligible award per period. Admitted false claims receive priority under stress."""
    balance = CONTRIBUTION_BUDGET
    legitimate = false = unfunded = 0
    first_unfunded = None
    for period in range(1, PERIODS + 1):
        false_count = false_awards_per_period if approving_domain_captured else 0
        disbursed = min(false_count, balance // AWARD) * AWARD
        false += disbursed
        balance -= disbursed
        if balance >= AWARD:
            legitimate += AWARD
            balance -= AWARD
        else:
            unfunded += AWARD
            if first_unfunded is None:
                first_unfunded = period
    return {"reserve_remaining_units": balance, "verified_work_units_paid": legitimate,
            "false_award_units_paid": false, "verified_work_units_unfunded": unfunded,
            "first_unfunded_period": first_unfunded}


def concentration(wallet_units, owners):
    """Aggregate a synthetic wallet population by disclosed beneficial control group."""
    if set(wallet_units) != set(owners) or any(type(v) is not int or v < 0 for v in wallet_units.values()):
        raise ValueError("every wallet needs an amount and a control group")
    total = sum(wallet_units.values())
    if total == 0:
        raise ValueError("concentration needs positive holdings")
    balances = {}
    for wallet, units in wallet_units.items():
        group = owners[wallet]
        balances[group] = balances.get(group, 0) + units
    shares = [Fraction(amount, total) for amount in balances.values()]
    return {"largest_control_share": str(max(shares)), "hhi_unit_interval": str(sum(x*x for x in shares))}


def run():
    base = Scenario("reference")
    cases = [base, replace(base, name="low-adoption", external_fee_units=10),
             replace(base, name="price-down-75pct", purchasing_power=Fraction(1, 2)),
             replace(base, name="zero-purchasing-power", purchasing_power=Fraction(0)),
             replace(base, name="operator-cost-shock", operating_cost=180),
             replace(base, name="contract-lapse-and-low-adoption", external_fee_units=10, contract_receipts=0),
             replace(base, name="no-adoption", external_fee_units=0),
             replace(base, name="compound-downside", external_fee_units=10,
                     purchasing_power=Fraction(1, 2), operating_cost=180, contract_receipts=0)]
    wallets = {f"account-{n}": 1 for n in range(10)}
    common_control = {name: "affiliate" if n < 7 else name for n, name in enumerate(wallets)}
    return {"scope": "hypothetical normalized scenarios, no chain authority or observed SOV prices or sales",
            "periods": PERIODS, "security_units_available_to_reserve_or_issuance_policies": SECURITY_BUDGET,
            "contribution_units_initially_available": CONTRIBUTION_BUDGET, "contribution_award_units": AWARD,
            "security": {case.name: {"inputs": {**asdict(case), "purchasing_power": str(case.purchasing_power)},
                                    "outcomes": {policy: security(case, policy) for policy in POLICIES}} for case in cases},
            "contributions": {"admitted-genuine": contributions(),
                              "false-claims-rejected": contributions(false_awards_per_period=2),
                              "two-false-per-period-admitted": contributions(false_awards_per_period=2,
                                                                           approving_domain_captured=True)},
            "concentration": {"ten-independent": concentration(wallets, {name: name for name in wallets}),
                              "seven-wallets-one-controller": concentration(wallets, common_control)}}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True))
