"""Validate source-bound qualification gates and render a bilingual local dashboard."""

import argparse
from datetime import datetime, timezone
import html
import json
from pathlib import Path
import re
import time
from urllib.parse import urlsplit


STATUSES = frozenset({"PASS", "FAIL", "BLOCKED", "ABSTAIN", "NOT RUN"})
FAMILIES = frozenset({
    "OPS", "TIME", "ETH", "AGIJOB", "STATE", "COMPUTE", "TRANSCENDENCE",
    "CRYPTOGENESIS", "AUTOGENESIS", "TRANSFORMATIONAL", "EVOLUTION",
    "INTEGRATION", "CIVILIZATION", "ECONOMICS", "SUPERIORITY", "SECURITY",
    "WALLET", "DEVELOPER", "RECOVERY", "COMMISSIONING", "RELEASE", "DOCUMENTATION",
})
DECISION_MINIMUMS = {
    "technical_completion": {"TIME-01", "ETH-01", "AGIJOB-01", "STATE-01", "COMPUTE-01",
                             "EVOLUTION-01", "INTEGRATION-01", "DEVELOPER-01"},
    "immutable_valueless_release": {"RELEASE-01", "DOCUMENTATION-01"},
    "production_valueless": {"COMMISSIONING-01", "OPS-05", "OPS-06", "OPS-07", "RELEASE-01"},
    "independent_security": {"SECURITY-01"},
    "sustained_operation": {"OPS-07", "COMMISSIONING-01"},
    "commercial_readiness": {"ECONOMICS-01", "AGIJOB-01"},
    "real_value_commissioning": {"COMMISSIONING-02"},
    "complete_system_superiority": {"SUPERIORITY-01"},
    "recursive_advancement": {"AUTOGENESIS-01", "INTEGRATION-01"},
}
RECORD_FIELDS = (
    "owner", "scope", "acceptance", "procedure", "negative_controls", "comparator",
    "independent_acceptance", "limitations", "next_action",
)
SHA = re.compile(r"[0-9a-f]{40}\Z")
GATE_ID = re.compile(r"[A-Z][A-Z0-9-]*-[0-9]{2,}\Z")
HEARTBEAT_SECONDS = 120


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def evidence_link(value):
    if not nonempty(value):
        return False
    url = urlsplit(value)
    if url.scheme:
        return url.scheme == "https" and bool(url.hostname)
    if url.netloc or not url.path:
        return False
    path = Path(url.path)
    return not path.is_absolute() and ".." not in path.parts


def validate(register):
    if register.get("schema") != "sovereign.omega-ascension.register.v1":
        raise ValueError("unsupported register schema")
    revision = register.get("qualification_source")
    if not isinstance(revision, str) or not SHA.fullmatch(revision):
        raise ValueError("qualification_source must be a full Git SHA")

    by_id = {}
    gates = register.get("gates", ())
    for gate in gates:
        identifier = gate.get("id")
        if not isinstance(identifier, str) or not GATE_ID.fullmatch(identifier) or identifier in by_id:
            raise ValueError(f"invalid or duplicate gate ID {identifier!r}")
        if gate.get("family") not in FAMILIES or gate.get("status") not in STATUSES:
            raise ValueError(f"{identifier}: invalid family or status")
        for field in RECORD_FIELDS:
            if not nonempty(gate.get(field)):
                raise ValueError(f"{identifier}: missing {field}")
        source = gate.get("source")
        if not isinstance(source, str) or not SHA.fullmatch(source):
            raise ValueError(f"{identifier}: missing full source SHA")
        references = gate.get("evidence")
        if not isinstance(references, list) or not all(map(evidence_link, references)):
            raise ValueError(f"{identifier}: invalid evidence reference")
        if gate["status"] == "PASS" and not references:
            raise ValueError(f"{identifier}: PASS requires inspectable evidence")
        by_id[identifier] = gate
    if {gate["family"] for gate in by_id.values()} != FAMILIES:
        raise ValueError("all mandate families need an explicit gate")

    visited = set()
    visiting = set()

    def visit(identifier):
        if identifier in visiting:
            raise ValueError(f"cyclic dependency at {identifier}")
        if identifier in visited:
            return
        visiting.add(identifier)
        gate = by_id[identifier]
        dependencies = gate.get("dependencies")
        if (not isinstance(dependencies, list) or any(dep not in by_id for dep in dependencies)
                or len(set(dependencies)) != len(dependencies)):
            raise ValueError(f"{identifier}: invalid dependencies")
        for dep in dependencies:
            visit(dep)
            if gate["status"] == "PASS" and by_id[dep]["status"] != "PASS":
                raise ValueError(f"{identifier}: PASS with an unsatisfied dependency {dep}")
        visiting.remove(identifier)
        visited.add(identifier)

    for identifier in by_id:
        visit(identifier)
    decisions = register.get("decisions", {})
    if set(decisions) != set(DECISION_MINIMUMS):
        raise ValueError("all commissioning decisions must be explicit")
    for decision, requirements in decisions.items():
        if (not isinstance(requirements, list) or not requirements
                or any(identifier not in by_id for identifier in requirements)
                or len(set(requirements)) != len(requirements)
                or not DECISION_MINIMUMS[decision].issubset(requirements)):
            raise ValueError(f"{decision}: invalid requirements")
    return by_id


def verdicts(register):
    gates = validate(register)
    result = {}
    for decision, requirements in register["decisions"].items():
        blockers = {identifier: gates[identifier]["status"] for identifier in requirements
                    if gates[identifier]["status"] != "PASS"}
        result[decision] = {"status": "BLOCKED" if blockers else "PASS", "open_requirements": blockers}
    return result


def operational_sample(report, now_ns):
    """Display an observation defensively, without accepting it as launch evidence."""
    if not isinstance(report, dict) or report.get("schema") != "sovereign.r13.operational-health.v1":
        return {"freshness": "UNAVAILABLE"}
    checked = report.get("wall_unix_ns")
    if not isinstance(checked, int) or isinstance(checked, bool) or not 0 < checked <= now_ns:
        return {"freshness": "UNKNOWN"}
    elapsed = (now_ns - checked) // 10**9
    readiness = report.get("readiness")
    head = report.get("head")
    readiness = readiness if isinstance(readiness, dict) else {}
    head = head if isinstance(head, dict) else {}
    return {
        "freshness": "RECORDED" if elapsed <= HEARTBEAT_SECONDS else "STALE",
        "age_seconds": elapsed,
        "recorded_at_utc": datetime.fromtimestamp(checked / 10**9, timezone.utc).isoformat(),
        "recorded_status": report.get("status"),
        "recorded_height": head.get("height"),
        "recorded_ready": readiness.get("distinct_ready_processes"),
        "recorded_quorum": readiness.get("required_quorum"),
        "eligibility_met": readiness.get("temporally_eligible"),
    }


def render_html(register, sample):
    gates = validate(register)
    decisions = verdicts(register)
    escape = lambda value: html.escape(str(value), quote=True)
    decision_rows = "".join(
        f'<tr><th scope="row">{escape(name.replace("_", " "))}</th>'
        f'<td class="{row["status"].lower()}">{row["status"]}</td>'
        f'<td>{escape(", ".join(row["open_requirements"]))}</td></tr>'
        for name, row in decisions.items()
    )
    gate_rows = []
    for identifier, gate in gates.items():
        links = " ".join(
            f'<a href="{escape(link)}">[{index}]</a>'
            for index, link in enumerate(gate["evidence"], 1)
        )
        gate_rows.append(
            f'<tr id="{escape(identifier)}"><th scope="row">{escape(identifier)}</th>'
            f'<td class="{gate["status"].lower()}">{gate["status"]}</td>'
            f'<td>{escape(gate["scope"])}</td><td>{escape(gate["next_action"])}</td>'
            f'<td>{links}</td></tr>'
        )
    live = " · ".join(
        f"{label} {escape(sample[key])}" for key, label in (
            ("freshness", "Freshness at export / fraîcheur à l’export"),
            ("recorded_at_utc", "Recorded UTC / observation UTC"),
            ("age_seconds", "Age / âge (s)"),
            ("recorded_height", "Height / hauteur"),
            ("recorded_ready", "Ready / prêts"),
            ("recorded_quorum", "Quorum"),
            ("eligibility_met", "Time eligible / Admissibilité temporelle"),
        ) if key in sample
    )
    return f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>SOVEREIGN Ω | Qualification</title>
<style>
:root{{color-scheme:dark}}body{{margin:0;background:#101623;color:#edf0f5;
font:16px/1.5 system-ui,sans-serif}}main{{max-width:76rem;margin:auto;padding:2rem 1rem}}
h1,h2{{line-height:1.15}}a{{color:#a3d0ff}}table{{border-collapse:collapse;width:100%}}
.wrap{{overflow:auto}}td,th{{text-align:left;vertical-align:top;padding:.65rem;border-bottom:1px solid #435169}}
th{{font-weight:650}}.blocked,.fail{{color:#ffbe9c}}.pass{{color:#a7e0bf}}code{{overflow-wrap:anywhere}}
</style><main>
<h1>SOVEREIGN Ω</h1><p>Qualification register / Registre de qualification</p>
<p>Qualified source under review / Source examinée <code>{escape(register["qualification_source"])}</code></p>
<h2>Original campaign / Campagne originale</h2><p>{live}</p>
<h2>Commissioning decisions / Décisions de mise en service</h2><div class="wrap"><table>
<thead><tr><th>Scope / Portée</th><th>Status / État</th><th>Open gates / Critères ouverts</th></tr></thead>
<tbody>{decision_rows}</tbody></table></div>
<h2>Evidence gates / Critères et preuves</h2><div class="wrap"><table><thead>
<tr><th>ID</th><th>Status / État</th><th>Scope / Portée</th>
<th>Next action / Action suivante</th><th>Evidence / Preuves</th></tr></thead>
<tbody>{"".join(gate_rows)}</tbody></table></div></main></html>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("register", type=Path)
    parser.add_argument("--health", type=Path, help="public operational observation")
    parser.add_argument("--html", type=Path, help="write a standalone bilingual status page")
    args = parser.parse_args()
    register = json.loads(args.register.read_text(encoding="utf-8"))
    health = json.loads(args.health.read_text(encoding="utf-8")) if args.health else None
    sample = operational_sample(health, time.time_ns())
    decisions = verdicts(register)
    if args.html:
        args.html.write_text(render_html(register, sample), encoding="utf-8")
    print(json.dumps({"decisions": decisions, "operational_observation": sample}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
