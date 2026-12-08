"""Read a pinned resilience register and evaluate its synthetic TEST scenarios."""

from argparse import ArgumentParser
from graphlib import CycleError, TopologicalSorter
from pathlib import Path
import re

from cryptogenesis.codec import canonical, digest, loads
from cryptogenesis.ledger import LedgerError, _integer, _object
from cryptogenesis.research_storage import read_bounded


SCHEMA = "sovereign.resilience-register.v1"
DEPENDENCIES = "sovereign.continuity-dependencies.v1"
REPORT = "sovereign.resilience-assessment.v1"
LIMIT = 256 * 1024
ID = re.compile(r"[a-z][a-z0-9-]{0,63}")
CAD = ("cash", "protected_cash", "due_at_start", "monthly_income", "monthly_cost")
SCOPE = "synthetic-test-planning"
MODES = ("normal", "degraded", "safely-suspended", "recovering", "restored")


def named(value, label):
    value = _object(value, label=label)
    if not 1 <= len(value) <= 100 or any(not ID.fullmatch(key) for key in value):
        raise LedgerError(f"{label}: expected 1 to 100 named records")
    return value


def references(value, allowed, label, *, optional=False):
    if (type(value) is not list or (not value and not optional)
            or any(type(item) is not str or item not in allowed for item in value)
            or len(value) != len(set(value))):
        raise LedgerError(f"{label}: expected unique known identifiers")


def description(value, label):
    if type(value) is not str or not value.strip():
        raise LedgerError(f"{label}: expected a description")


def load_register(path, dependencies_path, pin):
    register = loads(read_bounded(path, LIMIT), max_bytes=LIMIT)
    graph = loads(read_bounded(dependencies_path, LIMIT), max_bytes=LIMIT)
    _object(register, {"schema", "scope", "dependency_pin", "domains", "components", "services",
                       "risks", "scenarios"}, "resilience register")
    if register["schema"] != SCHEMA or register["scope"] != SCOPE or digest(SCHEMA, register) != pin:
        raise LedgerError("resilience register does not match the retained TEST pin")
    _object(graph, {"schema", "scope", "authorities", "dependencies"}, "continuity dependencies")
    if graph["schema"] != DEPENDENCIES or digest(DEPENDENCIES, graph) != register["dependency_pin"]:
        raise LedgerError("continuity dependencies do not match the pinned register")
    return register, validate(register, graph)


def validate(register, graph):
    domains = named(register["domains"], "failure domains")
    components = named(register["components"], "components")
    services = named(register["services"], "business-impact services")
    risks = named(register["risks"], "risks")
    scenarios = named(register["scenarios"], "scenarios")
    authorities = named(graph["authorities"], "authorities")
    dependencies = named(graph["dependencies"], "dependencies")

    for domain, label in domains.items():
        description(label, domain)
    for name, component in components.items():
        _object(component, {"dependency", "minimum", "members"}, name)
        references([component["dependency"]], dependencies, name)
        members = named(component["members"], f"{name} members")
        _integer(component["minimum"], 1, len(members), f"{name} minimum")
        for member, exposure in members.items():
            references(exposure, domains, f"{name}/{member}")

    mandatory = set()
    for name, service in services.items():
        _object(service, {"owner", "criticality", "priority", "tolerance_seconds", "rto_seconds",
                          "rpo_seconds", "minimum_service", "alternative", "requires", "upstream",
                          "minimum_cad_runway_months"}, name)
        references([service["owner"]], authorities, name)
        references(service["requires"], components, name)
        references(service["upstream"], services, name, optional=True)
        if service["criticality"] not in ("genesis", "operations", "scale"):
            raise LedgerError(f"{name}: unknown criticality")
        if service["criticality"] == "genesis":
            mandatory.add(name)
        _integer(service["priority"], 1, 100, f"{name} priority")
        tolerance = _integer(service["tolerance_seconds"], 0, 31_536_000, f"{name} tolerance")
        _integer(service["rto_seconds"], 0, tolerance, f"{name} RTO")
        _integer(service["rpo_seconds"], 0, 31_536_000, f"{name} RPO")
        _integer(service["minimum_cad_runway_months"], 0, 120, f"{name} CAD runway")
        for field in ("minimum_service", "alternative"):
            description(service[field], f"{name} {field}")

    covered = set()
    for name, risk in risks.items():
        _object(risk, {"category", "assets", "services", "common_causes", "scenario", "impact",
                       "uncertainty", "prevent", "detect", "owner", "contingency", "evidence_needed",
                       "residual", "acceptance_authority"}, name)
        references(risk["services"], services, name)
        references(risk["common_causes"], domains, name)
        references([risk["owner"]], authorities, name)
        references([risk["acceptance_authority"]], authorities, name)
        for field in ("category", "assets", "scenario", "impact", "uncertainty", "prevent", "detect",
                      "contingency", "evidence_needed", "residual"):
            description(risk[field], f"{name} {field}")
        covered.update(risk["services"])
    if not mandatory or covered != set(services):
        raise LedgerError("every business-impact service must be covered by a risk")

    for name, scenario in scenarios.items():
        _object(scenario, {"failed_domains", "withheld_trust", "cad_cents"}, name)
        references(scenario["failed_domains"], domains, name, optional=True)
        references(scenario["withheld_trust"], services, name, optional=True)
        cash = _object(scenario["cad_cents"], set(CAD), f"{name} CAD assumptions")
        for item in CAD:
            _integer(cash[item], 0, 10**15, f"{name} {item}")
        if cash["protected_cash"] > cash["cash"]:
            raise LedgerError(f"{name}: protected cash exceeds total cash")
    if "baseline" not in scenarios:
        raise LedgerError("a baseline scenario is required")
    if scenarios["baseline"]["failed_domains"] or scenarios["baseline"]["withheld_trust"]:
        raise LedgerError("baseline cannot assume a technical disruption")
    try:
        return list(TopologicalSorter({name: service["upstream"] for name, service in services.items()}).static_order())
    except CycleError:
        raise LedgerError("business-impact service dependencies contain a cycle") from None


def cash_stress(cash):
    """Reserve protected principal before testing immediate and monthly CAD obligations."""
    liquid = cash["cash"] - cash["protected_cash"]
    shortfall = max(0, cash["due_at_start"] - liquid)
    available = max(0, liquid - cash["due_at_start"])
    draw = max(0, cash["monthly_cost"] - cash["monthly_income"])
    months = 0 if shortfall else available // draw if draw else None
    return {"immediate_shortfall_cad_cents": shortfall, "remaining_cad_cents": available,
            "monthly_net_draw_cad_cents": draw, "full_months_covered": months}


def simulate(register, order, scenario):
    """Count each member once, then propagate suspended or degraded service to dependents."""
    lost = set(scenario["failed_domains"])
    withheld = set(scenario["withheld_trust"])
    capacity = {
        name: sum(lost.isdisjoint(exposure) for exposure in component["members"].values())
        for name, component in register["components"].items()
    }
    funding = cash_stress(scenario["cad_cents"])
    runway = funding["full_months_covered"]
    outcomes = {}
    for name in order:
        service = register["services"][name]
        blocked = [key for key in service["requires"] if capacity[key] < register["components"][key]["minimum"]]
        below_full = [key for key in service["requires"]
                      if capacity[key] < len(register["components"][key]["members"])]
        upstream = {key: outcomes[key]["mode"] for key in service["upstream"] if outcomes[key]["mode"] != "normal"}
        cash_hold = runway is not None and runway < service["minimum_cad_runway_months"]
        if blocked or cash_hold or name in withheld or "safely-suspended" in upstream.values():
            mode = "safely-suspended"
        elif below_full or upstream:
            mode = "degraded"
        else:
            mode = "normal"
        outcomes[name] = {"mode": mode, "below_minimum": blocked, "below_full": below_full,
                          "upstream_affected": upstream, "trust_withheld": name in withheld,
                          "cash_below_minimum": cash_hold}
    return {"capacity": capacity, "services": outcomes, "funding": funding,
            "at_risk": sorted(name for name, risk in register["risks"].items()
                              if lost.intersection(risk["common_causes"])
                              or any(outcomes[key]["mode"] != "normal" for key in risk["services"]))}


def assess(register, order, pin):
    return {
        "schema": REPORT, "scope": SCOPE, "register_pin": pin,
        "operating_mode": None,
        "observations": {name: None for name in (
            "live-health", "dependency-status", "backup-freshness", "recovery-infrastructure",
            "custody", "financial-sustainability", "incidents", "residual-risk-acceptance")},
        "modes": list(MODES),
        "genesis_findings": sorted(name for name, service in register["services"].items()
                                   if service["criticality"] == "genesis"),
        "scenarios": {name: simulate(register, order, scenario) for name, scenario in register["scenarios"].items()},
    }


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--register", type=Path, required=True)
    parser.add_argument("--dependencies", type=Path, required=True)
    parser.add_argument("--pin", required=True)
    args = parser.parse_args(argv)
    try:
        register, order = load_register(args.register, args.dependencies, args.pin)
        print(canonical(assess(register, order, args.pin)).decode("ascii"))
    except (OSError, ValueError) as error:
        parser.exit(2, f"resilience assessment refused: {error}\n")


if __name__ == "__main__":
    main()
