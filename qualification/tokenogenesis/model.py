"""Exact finite availability games. Money and probabilities use separate integer units."""

from dataclasses import dataclass
from itertools import product
from types import SimpleNamespace

from cryptogenesis.ledger import Ledger


SOURCE = "86b5dbd2a4f0d455a1c33411423fd4a91e31b2aa"
SEATS = ("seat-0", "seat-1", "seat-2", "seat-3")
ACTIONS = ("serve", "shirk", "exit")
FAMILIES = ("rc12_fee_share", "uniform_proof", "indexed_proof", "retainer_and_proof", "conventional_service")
WEIGHT = 100


def amount(value, name, limit=None):
    if type(value) is not int or value < 0 or (limit is not None and value > limit):
        raise ValueError(f"invalid {name}")
    return value


def identifier(value, name):
    if not isinstance(value, str) or not value or len(value) > 64 or not value.isascii() or not all(
        char.isalnum() or char in "-_." for char in value
    ):
        raise ValueError(f"invalid {name}")
    return value


def exact_fields(row, fields, name):
    if type(row) is not dict or set(row) != set(fields.split()):
        raise ValueError(f"invalid {name} fields")
    return row


@dataclass(frozen=True)
class Signal:
    honest: int
    shirking: int

    def __post_init__(self):
        amount(self.honest, "honest acceptance percentage", WEIGHT)
        amount(self.shirking, "shirking acceptance percentage", WEIGHT)


@dataclass(frozen=True)
class Offer:
    seat: str
    retainer: int
    bonus: int

    def __post_init__(self):
        if self.seat not in SEATS:
            raise ValueError("unknown seat")
        amount(self.retainer, "retainer")
        amount(self.bonus, "bonus")


@dataclass(frozen=True)
class Case:
    name: str
    costs: tuple[int, ...]
    outside: tuple[int, ...]
    controllers: tuple[str, ...]
    payer: str
    checker: str
    reviewer: str
    budget: int
    useful_value: int
    fee_stream: tuple[int, ...]
    fee_share_bps: int
    quoted: Signal
    tested: Signal
    proof_cost: int
    conventional_cost: int
    review_cost: int
    joint_shirking_gain: int

    @classmethod
    def read(cls, row):
        data = exact_fields(row, "name costs outside controllers payer checker reviewer budget useful_value fee_stream "
                            "fee_share_bps quoted tested proof_cost conventional_cost review_cost joint_shirking_gain",
                            "scenario")
        for field in ("name", "payer", "checker", "reviewer"):
            identifier(data[field], field)
        for field in ("costs", "outside", "controllers"):
            if type(data[field]) is not list or len(data[field]) != len(SEATS):
                raise ValueError(f"{field} must cover the four ordered seats")
        for value in data["controllers"]:
            identifier(value, "controller")
        for field in ("costs", "outside", "fee_stream"):
            if type(data[field]) is not list or len(data[field]) > 100:
                raise ValueError(f"invalid {field}")
            for value in data[field]:
                amount(value, field)
        for field in ("budget", "useful_value", "proof_cost", "conventional_cost", "review_cost", "joint_shirking_gain"):
            amount(data[field], field)
        amount(data["fee_share_bps"], "fee share", 10_000)
        fields = dict(data)
        for field in ("costs", "outside", "controllers", "fee_stream"):
            fields[field] = tuple(data[field])
        for field in ("quoted", "tested"):
            exact_fields(data[field], "honest shirking", "acceptance signal")
            fields[field] = Signal(**data[field])
        return cls(**fields)


def minimum_proof_reward(cost, signal):
    """Minimum integer bonus that strictly prefers serving to shirking."""
    amount(cost, "service cost")
    spread = signal.honest - signal.shirking
    return (WEIGHT * cost // spread + 1) if spread > 0 else None


def ceil_units(hundredths):
    return -(-hundredths // WEIGHT)


def market_offers(case, family):
    """Construct from the pricing assumptions, prior to stress evaluation."""
    if family == "conventional_service":
        # An externally costed deterministic verifier is a strong conditional comparator.
        return tuple(Offer(seat, max(0, outside - 1), cost + 1)
                     for seat, cost, outside in zip(SEATS, case.costs, case.outside, strict=True))
    if family not in FAMILIES[1:-1]:
        raise ValueError("unknown proof contract family")
    signal = case.quoted
    if signal.honest <= signal.shirking:
        return None
    offers = []
    for seat, cost, outside in zip(SEATS, case.costs, case.outside, strict=True):
        bonus = minimum_proof_reward(cost, signal)
        if family == "retainer_and_proof":
            retainer = max(0, ceil_units(WEIGHT * (cost + outside) - signal.honest * bonus))
        else:
            reservation = -(-WEIGHT * (cost + outside) // signal.honest)
            bonus, retainer = max(bonus, reservation), 0
        offers.append(Offer(seat, retainer, bonus))
    if family == "uniform_proof":
        maximum = max(offer.bonus for offer in offers)
        return tuple(Offer(seat, 0, maximum) for seat in SEATS)
    return tuple(offers)


def fee_credits(case):
    """Invoke the RC.12 implementation on private, caller-owned payout fixtures."""
    fixture = SimpleNamespace(_genesis={"native_fees": {"collector": "collector"},
                                        "validator_economics": {"share_bps": case.fee_share_bps}})
    state = {"validator_payees": {seat: seat for seat in SEATS}, "fee_fraction": 0, "reward_cursor": 0}
    totals = dict.fromkeys((*SEATS, "collector"), 0)
    for fee in case.fee_stream:
        credits = Ledger.split_fee(fixture, state, fee)
        if sum(credits.values()) != fee:
            raise ValueError("fee credits failed conservation")
        for account, credit in credits.items():
            totals[account] += credit
    return totals


def max_gain(case, utility):
    """Check every one-period profile relative to the all-serve reference."""
    worst = 0
    worst_choices = ("serve",) * len(SEATS)
    best_individual = 0
    for choices in product(ACTIONS, repeat=len(SEATS)):
        changed = [i for i, choice in enumerate(choices) if choice != "serve"]
        gain = sum(utility[i][choices[i]] - utility[i]["serve"] for i in changed)
        if choices.count("shirk") >= 2:
            gain += WEIGHT * case.joint_shirking_gain
        if len(changed) == 1:
            best_individual = max(best_individual, gain)
        if gain > worst:
            worst, worst_choices = gain, choices
    return best_individual, worst, worst_choices


def assess(case, family, *, stress, fees):
    """Compare feasible offers and retain refusals and conditional adverse results."""
    if family == "rc12_fee_share":
        offers = tuple(Offer(seat, fees[seat], 0) for seat in SEATS)
        signal, check_cost, appeal_cost = Signal(100, 100), 0, 0
        collector = fees["collector"]
    else:
        offers = market_offers(case, family)
        if offers is None:
            return {"family": family, "status": "ABSTAIN", "findings": ["quoted_signal_uninformative"]}
        if family == "conventional_service":
            signal, check_cost = Signal(100, 0), case.conventional_cost
        else:
            signal, check_cost = (case.tested if stress else case.quoted), case.proof_cost
        appeal_cost, collector = case.review_cost, 0
    utility = [
        {"serve": WEIGHT * (offer.retainer - cost) + signal.honest * offer.bonus,
         "shirk": WEIGHT * offer.retainer + signal.shirking * offer.bonus,
         "exit": WEIGHT * outside}
        for offer, cost, outside in zip(offers, case.costs, case.outside, strict=True)
    ]
    individual, coalition, choices = max_gain(case, utility)
    max_expense = sum(x.retainer + x.bonus for x in offers) + check_cost + len(SEATS) * appeal_cost + collector
    # Expense assumes the maximum number of appeals. Transfers are excluded from social surplus.
    # The comparator assumes the published fee stream was otherwise finalized.
    expected_cost_bound = sum(WEIGHT * x.retainer + signal.honest * x.bonus for x in offers)
    evidence_expense = check_cost + len(SEATS) * appeal_cost
    expected_cost_bound += WEIGHT * (evidence_expense + collector)
    surplus = case.useful_value - sum(case.costs) - sum(case.outside) - evidence_expense
    findings = []
    if len(set(case.controllers)) < len(SEATS):
        findings.append("common_service_controller")
    if family != "rc12_fee_share" and len({case.payer, case.checker, case.reviewer, *case.controllers}) != len(SEATS) + 3:
        findings.append("checker_or_reviewer_affiliation_conflict")
    if max_expense > case.budget:
        findings.append("insufficient_worst_case_funding")
    if any(row["serve"] <= row["shirk"] for row in utility):
        findings.append("service_not_strictly_preferred")
    if any(row["serve"] < row["exit"] for row in utility):
        findings.append("voluntary_participation_failed")
    if coalition > 0:
        findings.append("profitable_bounded_deviation")
    if surplus <= 0 or expected_cost_bound > WEIGHT * case.useful_value:
        findings.append("complete_cost_value_gate_failed")
    return {"family": family, "status": "FAIL" if findings else "PASS", "findings": findings,
            "offers": [{"seat": offer.seat, "retainer": offer.retainer, "bonus": offer.bonus} for offer in offers],
            "max_expense": max_expense, "expected_payer_expense_bound_hundredths": expected_cost_bound,
            "scenario_surplus_lower_bound": surplus, "checker_honest_rejection_pct": WEIGHT - signal.honest,
            "deviation_gain_hundredths": coalition, "unilateral_gain_hundredths": individual,
            "strongest_deviation": list(choices), "profiles_examined": len(ACTIONS) ** len(SEATS)}


def frontier(results):
    """Return the nondominated feasible designs without collapsing dimensions into a score."""
    eligible = [row for row in results if row["status"] == "PASS"]
    def dimensions(row):
        return (-row["scenario_surplus_lower_bound"], row["max_expense"],
                row["expected_payer_expense_bound_hundredths"], row["checker_honest_rejection_pct"])

    def dominates(left, right):
        return left != right and all(a <= b for a, b in zip(left, right, strict=True))

    points = [(row["family"], dimensions(row)) for row in eligible]
    return [family for family, point in points if not any(dominates(other, point) for _, other in points)]
