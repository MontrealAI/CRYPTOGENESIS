"""Passive A24 evidence intake. No generic authorization or activation output."""
import csv
from pathlib import Path
import sys

from cryptogenesis import frontier_adapter
from cryptogenesis.research_storage import retain, retained, sha256
from qualification.autogenesis_omega.study import meter
from qualification.civilization_instrument import discovery
from bind32 import need
from bind35 import PIN

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FIELDS = "id source kind cause component incumbent alternative workload criterion residual case".split()


def read():
    with (HERE/"lessons35.psv").open() as stream:
        reader = csv.DictReader(stream, delimiter="|")
        need(reader.fieldnames == FIELDS, "schema")
        records = list(reader)
    need(len(records) == len({r["id"] for r in records}) >= 11, "inventory")
    for r in records:
        need(set(r) == set(FIELDS) and all(v and v.strip() for v in r.values()), "missing evidence")
        need(r["source"].startswith("https://") and r["case"] in
             {f"R35-{j:02}" for j in range(1, 9)}, "scope")
        path = (ROOT/r["component"]).resolve()
        need(path.is_relative_to(ROOT) and path.is_file(), "component")
        r["component_sha256"] = discovery.sha(path.read_bytes())
    return records


def compare(a, b):
    """Integer measurements only. A Pareto gain can request review, never authority."""
    context = {"work", "rights", "threat", "quality", "resources", "origin", "baseline"}
    costs = {"wall_ns", "cpu_ns", "peak_bytes", "storage", "wire", "energy_mj", "cost_micros"}
    flags = {"independent", "finality", "ownership", "obligations", "supply", "recovery"}
    for arm in (a, b):
        need(set(arm) == context | costs | flags, "incomplete comparison")
        need(all(type(arm[k]) is str and arm[k].strip() for k in context), "context")
        need(all(type(arm[k]) is int and arm[k] >= 0 for k in costs), "unmeasured cost")
        need(all(arm[k] is True for k in flags), "unsupported assurance")
    need(all(a[k] == b[k] for k in context), "unmatched")
    if all(b[k] >= a[k] for k in costs):
        return "retain incumbent"
    if any(b[k] > a[k] for k in costs):
        return "tradeoff unresolved"
    return "refer for independent predecessor review"


def cycle(out, prior=None):
    rows, metrics = meter(read)
    need(discovery.UP == frontier_adapter.UPSTREAM_COMMIT, "research lineage")
    record = dict(schema="research.a24.v1", edition=PIN, authority="none",
                  profile="sovereign.r35.isolated.test.1", upstream=discovery.UP,
                  records=rows, disposition="HOLD", independent=False, complete_costs=False,
                  protocol="Articles 15, 17-19", study=sha256((HERE/"study35.md").read_bytes()))
    if prior:
        old = retained(out, prior)
        need(old["schema"] == record["schema"] and old["edition"] == PIN, "predecessor")
        if {k: old[k] for k in record} == record:
            return prior
    receipt = retain(out, dict(record, previous=prior, intake_only=metrics))
    need(retained(out, receipt)["records"] == rows, "readback")
    return receipt


if __name__ == "__main__":
    print(cycle(Path(sys.argv[1]), *sys.argv[2:]))


def compare36(options):
    """A24 screen for matched, already assessed TEST options. Retain counterexamples."""
    context = {"purpose","parties","rights","security","quality","authority","exit","funding",
               "consent","law","failure","remedy","dependencies","residual"}
    costs = {"setup","operation","maintenance","recovery","exit_cost","risk","interventions",
             "commitments","third_party"}
    need(len(options) >= 3 and len({x["name"] for x in options}) == len(options), "alternatives")
    result = {}
    base = options[0]
    for x in options:
        need(set(x) == context | costs | {"name","qualified"}, "incomplete lifecycle")
        need(all(type(x[k]) is str and x[k].strip() for k in context | {"name"}), "evidence")
        need(all(type(x[k]) is int and x[k] >= 0 for k in costs), "unmeasured exposure")
        need(base["qualified"] is True, "baseline")
        if x["qualified"] is not True or any(x[k] != base[k] for k in context-{"dependencies","residual"}):
            result[x["name"]] = "refuse substitution"
        elif any(x[k] > base[k] for k in costs):
            result[x["name"]] = "retain or reassess tradeoff"
        elif any(x[k] < base[k] for k in costs):
            result[x["name"]] = "refer improvement for review"
        else:
            result[x["name"]] = "reuse"
    return result
