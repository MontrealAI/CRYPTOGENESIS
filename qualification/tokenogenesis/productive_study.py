"""Source-bound productive construction experiments and exact reference accounting."""

from dataclasses import replace
from fractions import Fraction
from hashlib import sha256
from importlib.resources import files
from itertools import combinations, product

from cryptogenesis.codec import digest, loads

from .construction import Buyer, Outcome, Project, checked_candidate, conventional, search
from .model import exact_fields


REFERENCE = "Invent the Economy, sections 5.1-5.5 and 6.1"
R1 = "2a1fba7cb117d4eda6683d0c586074e73092a118"
SCHEMA = "tokenogenesis-productive-r2-v1"


def authored(count=4, probability=8000, core=600_000, route=0, capital=900_000):
    buyers = tuple(Buyer(f"buyer-{i + 1}", 360_000, 300_000, 0, 75_000, 0, True) for i in range(count))
    success = Outcome("qualifies", probability, tuple(buyer.name for buyer in buyers), 0)
    outcomes = (success, Outcome("fails", 10_000 - probability, (), 0)) if probability < 10_000 else (success,)
    return Project("authored-example", buyers, outcomes, core, 0, route, 0, capital, core, True, False)


def freeze():
    folder = files(__package__)
    registered = {"schema": SCHEMA, "parent_research_revision": R1, "source": REFERENCE,
                  "calibration": authored().document(), "unit": "hypothetical USD",
                  "model_source_sha256": {name: sha256(folder.joinpath(name).read_bytes()).hexdigest()
                                          for name in ("construction.py", "productive_study.py")},
                  "selection": ["verified participation and rights", "solvent cash prefixes under every declared outcome",
                                "positive exact expectation", "worst contribution within risk budget",
                                "maximize expectation then minimize prefunding"],
                  "tie_break": "first declared subset, construction mode and invoice timing in enumeration order",
                  "comparator": "conventional exhaustive procurement and cash-prefix arithmetic on the same input space"}
    return {**registered, "freeze_id": digest("tokenogenesis-productive-freeze-v1", registered)}


def conventional_choice(project):
    best = None
    compared = passed = 0
    for count in range(1, len(project.buyers) + 1):
        for buyers in combinations(project.buyers, count):
            for shared, staged in product((False, True), repeat=2):
                expected, prefunding, _, result = conventional(project, buyers, shared, staged)
                compared += 1
                if result != "PASS":
                    continue
                passed += 1
                score = (Fraction(expected), -prefunding)
                if best is None or score > best[0]:
                    best = (score, {"buyers": [buyer.name for buyer in buyers],
                                    "construction": "shared" if shared else "separate",
                                    "invoice_timing": "staged" if staged else "batch",
                                    "expected_contribution": expected, "required_prefunding": prefunding})
    return {"evaluated": compared, "passed": passed, "selected": best[1] if best else None}


def compare(project):
    proposal = search(project)
    baseline = conventional_choice(project)
    selection = proposal["selected"]
    if selection is not None:
        selection = {key: selection[key] for key in ("buyers", "construction", "invoice_timing",
                                                      "expected_contribution", "required_prefunding")}
    if ({"evaluated": proposal["evaluated"], "passed": proposal["passed"], "selected": selection} != baseline):
        raise ValueError("the productive construction and optimized conventional comparator disagree")
    return {"model": project.document(), "construction": proposal, "conventional": baseline,
            "comparison": "TIE" if selection else "BOTH_ABSTAIN"}


def reference_grid():
    cases = passed = 0
    for count, probability, core, route, adequate in product(range(1, 9), (2000, 4000, 6000, 8000, 10_000),
                                                            (0, 150, 300, 450, 600, 900, 1200), (0, 10, 40, 100),
                                                            (False, True)):
        required = (core + count * (75 + route)) * 1000
        project = authored(count, probability, core * 1000, route * 1000, required if adequate else required - 1000)
        plan = checked_candidate(project, project.buyers, "shared", "batch")
        expectation = Fraction(probability, 10_000) * count * (225 - route) * 1000 - core * 1000
        accept = expectation > 0 and adequate
        if (Fraction(plan["expected_contribution"]) != expectation or plan["required_prefunding"] != required
                or (plan["status"] == "PASS") != accept):
            raise ValueError("the reference cash-grid identity failed")
        cases += 1
        passed += accept
    return {"cases": cases, "pass": passed, "rejected": cases - passed}


def earned_successor(opening):
    result = []
    success = next(path for path in opening["paths"] if path["outcome"] == "qualifies")
    earned = success["terminal_liquid"] - authored().capital
    first_probability = Fraction(success["probability_weight"], 10_000)
    for core, probability in ((300_000, 8000), (150_000, 8000), (150_000, 2000)):
        case = authored(2, probability, core, capital=earned)
        row = checked_candidate(case, case.buyers, "shared", "batch")
        joint = Fraction(opening["expected_contribution"])
        terminal = []
        if row["status"] == "PASS":
            joint += first_probability * Fraction(row["expected_contribution"])
            terminal = [{"path": "first_fails", "probability": "1/5", "cash": 300_000}]
            terminal.extend({"path": path["outcome"], "probability": str(first_probability *
                             Fraction(path["probability_weight"], 10_000)),
                             "cash": authored().capital + path["terminal_liquid"]} for path in row["paths"])
        result.append({"supplied_setup_cost": core, "supplied_probability_weight": probability,
                       "earned_funding_available": earned, "protected_reserve": authored().capital,
                       "second_attempt": row["status"] == "PASS", "expected_second_contribution": row["expected_contribution"],
                       "second_prefunding": row["required_prefunding"], "findings": row["findings"],
                       "expected_joint_contribution": int(joint), "terminal_paths": terminal})
    return result


def reproduce():
    example = authored()
    base = compare(example)
    opening = base["construction"]["selected"]
    controls = {}
    for name, policy in ("route_40k", replace(example, route=40_000)), ("route_boundary", replace(example, route=37_500)), (
            "no_shared_rights", replace(example, shareable=False)), ("lower_probability", authored(probability=6000)), (
            "unfunded_prefix", replace(example, capital=700_000)):
        controls[name] = checked_candidate(policy, policy.buyers, "shared", "batch")
    controls["single_buyer"] = checked_candidate(example, example.buyers[:1], "separate", "batch")
    controls["four_separate"] = checked_candidate(example, example.buyers, "separate", "batch")
    return {"reference": REFERENCE, "four_buyers": base, "controls": controls,
            "expected_buyer_surplus": 192_000, "expected_joint_surplus": 312_000,
            "grid": reference_grid(), "earned_successor": earned_successor(opening)}


def confirm(frozen):
    if frozen != freeze():
        raise ValueError("the research inputs differ from the source-bound calibration record")
    source = files(__package__).joinpath("productive-cases.json").read_bytes()
    document = exact_fields(loads(source), "schema cases", "confirmation cohort")
    if document["schema"] != SCHEMA or type(document["cases"]) is not list:
        raise ValueError("unrecognized confirmation cohort")
    projects = [Project.read(row) for row in document["cases"]]
    if len({case.name for case in projects}) != len(projects):
        raise ValueError("confirmation cases must have distinct names")
    cases = {case.name: compare(case) for case in projects}
    prefix, staged = (cases[name]["construction"] for name in ("unfunded-despite-margin", "early-earned-invoices"))
    batch_case = next(case for case in projects if case.name == "unfunded-despite-margin")
    batch = checked_candidate(batch_case, batch_case.buyers, "shared", "batch")
    selected = staged["selected"]
    if (prefix["decision"] != "ABSTAIN" or "unfunded_cash_prefix" not in batch["findings"] or selected is None
            or selected["invoice_timing"] != "staged" or selected["expected_contribution"] != batch["expected_contribution"]):
        raise ValueError("the registered funding challenge failed to reproduce")
    return {"schema": SCHEMA, "freeze_id": frozen["freeze_id"], "case_source_sha256": sha256(source).hexdigest(),
            "scope": "synthetic models in USD and separate valueless native executables",
            "reference": reproduce(), "confirmation": cases,
            "challenge": {"claim": "positive terminal contribution makes an otherwise identical project financeable",
                          "adjudication": "supported_and_material", "counterexample": prefix["decision"],
                          "affected_decision": "funded construction eligibility", "remedy": "modeled earned staged invoices",
                          "before": batch["required_prefunding"], "after": selected["required_prefunding"],
                          "capital": batch_case.capital, "restored_contribution": selected["expected_contribution"]},
            "tiers": {"technical_reference": "CHECKED", "economic_viability": "MODEL_ONLY",
                      "actual_voluntary_participation": "NOT_RUN", "market_exchange": "NOT_RUN",
                      "repeatable_market": "NOT_RUN"},
            "successor_verdicts": {"useful_construction": "MODEL_ONLY", "inheritance": "ACCOUNTING_ILLUSTRATION_ONLY",
                                   "constructor_advantage": "NONE_OBSERVED", "learning_improvement": "NOT_RUN"}}
