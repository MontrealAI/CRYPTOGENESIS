"""Exact, bounded cash paths for shared construction. All inputs are hypothetical."""

from dataclasses import asdict, dataclass
from fractions import Fraction
from itertools import combinations

from cryptogenesis.codec import MAX_INT, digest

from .model import amount, exact_fields, identifier


# Leave room for all buyers' costs and receipts in one canonical cash record.
AMOUNT_LIMIT = MAX_INT // 64


@dataclass(frozen=True)
class Buyer:
    name: str
    value: int
    quote: int
    deposit: int
    delivery: int
    support: int
    committed: bool

    @classmethod
    def read(cls, record):
        row = exact_fields(record, "name value quote deposit delivery support committed", "buyer")
        identifier(row["name"], "buyer name")
        for field in ("value", "quote", "deposit", "delivery", "support"):
            amount(row[field], field, AMOUNT_LIMIT)
        if type(row["committed"]) is not bool or row["deposit"] > row["quote"]:
            raise ValueError("invalid modeled buyer commitment or deposit")
        return cls(**row)


@dataclass(frozen=True)
class Outcome:
    name: str
    weight: int
    accepted: tuple[str, ...]
    dispute: int

    @classmethod
    def read(cls, record, names):
        row = exact_fields(record, "name weight accepted dispute", "outcome")
        identifier(row["name"], "outcome name")
        if not 0 < amount(row["weight"], "probability weight", 10_000):
            raise ValueError("probability weight must be positive")
        amount(row["dispute"], "dispute cost", AMOUNT_LIMIT)
        accepted = row["accepted"]
        if (type(accepted) is not list or any(type(name) is not str or name not in names for name in accepted)
                or len(accepted) != len(set(accepted))):
            raise ValueError("an outcome must declare distinct known buyers")
        return cls(row["name"], row["weight"], tuple(accepted), row["dispute"])


@dataclass(frozen=True)
class Project:
    name: str
    buyers: tuple[Buyer, ...]
    outcomes: tuple[Outcome, ...]
    core: int
    preparation: int
    route: int
    financing: int
    capital: int
    risk_budget: int
    shareable: bool
    stages_permitted: bool

    @classmethod
    def read(cls, record):
        row = exact_fields(record, "name buyers outcomes core preparation route financing capital risk_budget "
                           "shareable stages_permitted", "construction")
        identifier(row["name"], "construction name")
        for field in ("core", "preparation", "route", "financing", "capital", "risk_budget"):
            amount(row[field], field, AMOUNT_LIMIT)
        for flag in ("shareable", "stages_permitted"):
            if type(row[flag]) is not bool:
                raise ValueError(f"invalid {flag} permission assumption")
        if type(row["buyers"]) is not list or not 1 <= len(row["buyers"]) <= 8:
            raise ValueError("the exhaustive research profile needs one to eight buyers")
        if type(row["outcomes"]) is not list or not 1 <= len(row["outcomes"]) <= 16:
            raise ValueError("the research profile needs one to sixteen explicit outcomes")
        buyers = tuple(Buyer.read(buyer) for buyer in row["buyers"])
        names = {buyer.name for buyer in buyers}
        outcomes = tuple(Outcome.read(outcome, names) for outcome in row["outcomes"])
        if len(names) != len(buyers) or len({r.name for r in outcomes}) != len(outcomes):
            raise ValueError("buyer and outcome names must be unique")
        if sum(outcome.weight for outcome in outcomes) != 10_000:
            raise ValueError("outcomes must account for the complete probability mass")
        return cls(**{**row, "buyers": buyers, "outcomes": outcomes})

    def document(self):
        record = asdict(self)
        record["buyers"] = [asdict(buyer) for buyer in self.buyers]
        record["outcomes"] = [{**asdict(outcome), "accepted": list(outcome.accepted)} for outcome in self.outcomes]
        return record


def format_exact(value):
    """Preserve every numerator and denominator when the result is fractional."""
    return int(value) if value.denominator == 1 else str(value)


def cash_events(project, buyers, core, timing, outcome):
    """Emit events with separate working cash, customer deposits and support provision."""
    events = []

    def event(kind, subject, liquid=0, deposits=0, support=0):
        events.append({"kind": kind, "subject": subject, "liquid_delta": liquid,
                       "customer_escrow_delta": deposits, "support_reserve_delta": support})

    for buyer in buyers:
        event("customer_deposit", buyer.name, deposits=buyer.deposit)
    event("shared_core" if core == "shared" else "separate_cores", "project",
          liquid=-project.core * (1 if core == "shared" else len(buyers)))
    event("preparation", "project", liquid=-project.preparation)
    event("financing", "project", liquid=-project.financing)
    event("dispute", outcome.name, liquid=-outcome.dispute)

    accepted = {buyer.name for buyer in buyers if buyer.name in outcome.accepted}

    def deliver(buyer):
        event("delivery", buyer.name, liquid=-buyer.delivery - project.route)
        event("reserve_support", buyer.name, liquid=-buyer.support, support=buyer.support)

    def accept(buyer):
        event("authorized_invoice", buyer.name, liquid=buyer.quote, deposits=-buyer.deposit)

    for buyer in buyers:
        if buyer.name not in accepted:
            event("refund_deposit", buyer.name, deposits=-buyer.deposit)
            continue
        deliver(buyer)
        if timing == "staged":
            accept(buyer)
    if timing == "batch":
        for buyer in buyers:
            if buyer.name in accepted:
                accept(buyer)
    for buyer in buyers:
        if buyer.name in accepted:
            event("consume_support", buyer.name, support=-buyer.support)
    return events


def trace(events, opening):
    liquid, deposits, support, floor = opening, 0, 0, opening
    for entry in events:
        liquid += entry["liquid_delta"]
        deposits += entry["customer_escrow_delta"]
        support += entry["support_reserve_delta"]
        if deposits < 0 or support < 0:
            raise ValueError("a restricted balance cannot go negative")
        floor = min(floor, liquid)
    if deposits or support:
        raise ValueError("the terminal path leaves a restricted balance outstanding")
    return floor, liquid


def check_events(project, buyers, core, timing, outcome, events):
    """Check every cash row, including ownership of restricted funds and when receipts are earned."""
    deposits, ready, support = set(), set(), set()
    accepted = {buyer.name for buyer in buyers if buyer.name in outcome.accepted}
    expected = []
    for buyer in buyers:
        expected.append(("customer_deposit", buyer.name, 0, buyer.deposit, 0))
    expected.extend([
        ("shared_core" if core == "shared" else "separate_cores", "project",
         -project.core * (1 if core == "shared" else len(buyers)), 0, 0),
        ("preparation", "project", -project.preparation, 0, 0),
        ("financing", "project", -project.financing, 0, 0),
        ("dispute", outcome.name, -outcome.dispute, 0, 0),
    ])
    fixed = len(expected)
    deliverable = {buyer.name: buyer for buyer in buyers}
    done = {name: set() for name in deliverable}
    observed_fixed = []
    next_delivery = iter(name for name in deliverable if name in accepted)
    open_invoice = None
    for index, entry in enumerate(events):
        row = exact_fields(entry, "kind subject liquid_delta customer_escrow_delta support_reserve_delta", "cash row")
        kind, name = row["kind"], row["subject"]
        deltas = (row["liquid_delta"], row["customer_escrow_delta"], row["support_reserve_delta"])
        if any(type(delta) is not int for delta in deltas):
            raise ValueError("cash deltas must be exact integers")
        if index < fixed:
            observed_fixed.append((kind, name, *deltas))
            if kind == "customer_deposit":
                deposits.add(name)
            continue
        if name not in deliverable or kind in done[name]:
            raise ValueError("unknown buyer or duplicate obligation")
        buyer = deliverable[name]
        if kind == "delivery" and name in accepted and name in deposits:
            if name != next(next_delivery, None) or (timing == "staged" and open_invoice is not None):
                raise ValueError("delivery or earned receipt is outside the declared order")
            open_invoice = name if timing == "staged" else None
            target = (-buyer.delivery - project.route, 0, 0)
        elif kind == "reserve_support" and "delivery" in done[name]:
            target = (-buyer.support, 0, buyer.support)
            support.add(name)
            ready.add(name)
        elif (kind == "authorized_invoice" and name in deposits and name in ready
              and (timing == "staged" or ready == accepted)):
            target = (buyer.quote, -buyer.deposit, 0)
            deposits.remove(name)
            open_invoice = None
        elif kind == "refund_deposit" and name in deposits and name not in accepted:
            target = (0, -buyer.deposit, 0)
            deposits.remove(name)
        elif kind == "consume_support" and name in support and "authorized_invoice" in done[name]:
            target = (0, 0, -buyer.support)
            support.remove(name)
        else:
            raise ValueError("a cash row lacks an earned invoice or funded obligation")
        if deltas != target:
            raise ValueError("cash does not reconcile with the buyer's terms")
        done[name].add(kind)
    all_accepted = {"delivery", "reserve_support", "authorized_invoice", "consume_support"}
    if (observed_fixed != expected or deposits or support
            or any(kinds != (all_accepted if name in accepted else {"refund_deposit"}) for name, kinds in done.items())):
        raise ValueError("the cash path did not discharge every obligation in scope")
    return trace(events, project.capital)


def conditions(project, buyers, core, timing):
    failures = []
    if core == "shared" and not project.shareable:
        failures.append("shared_use_rights_unavailable")
    if timing == "staged" and not project.stages_permitted:
        failures.append("early_invoice_terms_unavailable")
    if any(not buyer.committed for buyer in buyers):
        failures.append("purchase_commitment_missing")
    if any(buyer.value < buyer.quote for buyer in buyers):
        failures.append("buyer_participation_fails")
    return failures


def evaluate(project, buyers, core, timing, *, retain_events=False):
    if core not in ("shared", "separate") or timing not in ("batch", "staged") or not buyers:
        raise ValueError("invalid construction plan")
    failures = conditions(project, buyers, core, timing)
    expected, required, worst = Fraction(0), 0, 0
    paths = []
    for outcome in project.outcomes:
        events = cash_events(project, buyers, core, timing, outcome)
        floor, terminal = (check_events(project, buyers, core, timing, outcome, events)
                           if retain_events else trace(events, project.capital))
        expected += Fraction((terminal - project.capital) * outcome.weight, 10_000)
        worst = min(worst, terminal - project.capital)
        required = max(required, project.capital - floor)
        row = {"outcome": outcome.name, "probability_weight": outcome.weight, "minimum_liquid": floor,
               "terminal_liquid": terminal, "venture_contribution": terminal - project.capital}
        if retain_events:
            row["events"] = events
        paths.append(row)
    if expected <= 0:
        failures.append("no_strict_expected_contribution")
    if required > project.capital:
        failures.append("unfunded_cash_prefix")
    if -worst > project.risk_budget:
        failures.append("downside_exceeds_risk_budget")
    return {"buyers": [buyer.name for buyer in buyers], "construction": core, "invoice_timing": timing,
            "status": "PASS" if not failures else "FAIL", "findings": failures,
            "expected_contribution": format_exact(expected), "required_prefunding": required,
            "funding_gap": max(0, required - project.capital), "worst_contribution": worst, "paths": paths}


def conventional(project, buyers, shared, staged):
    """Independent arithmetic reference, without an event stream or candidate evaluator."""
    full_core = project.core if shared else project.core * len(buyers)
    fixed = full_core + project.preparation + project.financing
    expected, required, downside = Fraction(0), 0, 0
    for outcome in project.outcomes:
        selected = [buyer for buyer in buyers if buyer.name in outcome.accepted]
        expenditure = [buyer.delivery + buyer.support + project.route for buyer in selected]
        net = sum(buyer.quote for buyer in selected) - sum(expenditure) - fixed - outcome.dispute
        expected += Fraction(net * outcome.weight, 10_000)
        downside = min(downside, net)
        # Cash receipts settle only after the corresponding cost has become payable.
        prefix = 0
        if staged:
            running = 0
            for buyer, cost in zip(selected, expenditure, strict=True):
                prefix = max(prefix, running + cost)
                running += cost - buyer.quote
        else:
            prefix = sum(expenditure)
        required = max(required, fixed + outcome.dispute + prefix)
    permitted = ((not shared or project.shareable) and (not staged or project.stages_permitted)
                 and all(buyer.committed and buyer.value >= buyer.quote for buyer in buyers))
    admissible = permitted and expected > 0 and required <= project.capital and -downside <= project.risk_budget
    return (format_exact(expected), required, downside, "PASS" if admissible else "FAIL")


def checked_candidate(project, buyers, core, timing, *, events=False):
    plan = evaluate(project, buyers, core, timing, retain_events=events)
    observed = tuple(plan[field] for field in ("expected_contribution", "required_prefunding", "worst_contribution", "status"))
    if observed != conventional(project, buyers, core == "shared", timing == "staged"):
        raise ValueError("the cash-path implementation and independent conventional calculation disagree")
    return plan


def search(project):
    winner = None
    winning_inputs = None
    compared = passed = 0
    for count in range(1, len(project.buyers) + 1):
        for buyers in combinations(project.buyers, count):
            for core in ("separate", "shared"):
                for timing in ("batch", "staged"):
                    plan = checked_candidate(project, buyers, core, timing)
                    compared += 1
                    if plan["status"] != "PASS":
                        continue
                    passed += 1
                    score = (Fraction(plan["expected_contribution"]), -plan["required_prefunding"])
                    if winner is None or score > winner:
                        winner, winning_inputs = score, (buyers, core, timing)
    selected = checked_candidate(project, *winning_inputs, events=True) if winning_inputs else None
    return {"evaluated": compared, "passed": passed, "selected": selected,
            "decision": "MODEL_VIABLE" if selected else "ABSTAIN",
            "evidence_id": digest("tokenogenesis-productive-construction-v1", [project.document(), selected])}
