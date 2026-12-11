"""Bounded local research, independent of protected network actions.

python -m qualification.civilization_trials run [--archive]
python -m qualification.civilization_trials example > paired.json
python -m qualification.civilization_trials compare paired.json PLAN_SHA256
python -m qualification.civilization_trials population --help
"""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
import json
import subprocess
from time import time

from cryptogenesis import codec
from cryptogenesis.research_storage import read_bounded, sha256
from . import civilization_trials_comparison as paired
from .civilization_trials_delay import rehearse
from .superiority.atlas import ceildiv, portable, require

HERE = Path(__file__).resolve().parent
POPULATION = 10**14
MODEL_PIN = "23b4db81b20c6422dff807b51b7ff23d5955421e4627335bc9323bc1ea8fc087"


def layout(population, share_pct, fast_per_second, domain_per_second):
    """Represent a disjoint, exactly invertible population with at most two classes."""
    paired.number(population, 1, 10**78 - 1)
    paired.number(share_pct, 0, 100)
    paired.number(fast_per_second, 1)
    paired.number(domain_per_second, 1)
    fast = population * share_pct // 100
    groups = []
    first = domain = offered = 0
    for count, rate in ((fast, 60 * fast_per_second), (population - fast, 1)):
        if not count:
            continue
        size = min(1_000_000, 30 * domain_per_second // rate)
        require(size > 0, "one participant exceeds the nominal service allowance")
        allocated = ceildiv(count, size)
        groups.append({"first": first, "count": count, "width": size, "domain": domain,
                       "domains": allocated, "demand_each_per_minute": rate})
        first += count
        domain += allocated
        offered += count * rate
    return {"population": population, "offered_per_minute": offered, "domains": domain, "groups": groups}


def locate(model, index):
    paired.number(index, 0, model["population"] - 1)
    for g in model["groups"]:
        offset = index - g["first"]
        if 0 <= offset < g["count"]:
            d, slot = divmod(offset, g["width"])
            return d + g["domain"], slot
    raise ValueError("missing participant")


def identify(model, domain, slot):
    paired.number(domain, 0, model["domains"] - 1)
    for g in model["groups"]:
        d = domain - g["domain"]
        if 0 <= d < g["domains"]:
            offset = d * g["width"] + paired.number(slot, 0, g["width"] - 1)
            require(offset < g["count"], "unpopulated slot")
            return g["first"] + offset
    raise ValueError("unknown domain")


def enrollment(registered, *, seats, parallel, assignments_per_interval, churn_bps):
    """Lower-bound sweep for a hypothetical disjoint rotation with churn overhead."""
    paired.number(registered, 1, 10**78 - 1)
    paired.number(seats, 1, 10**6)
    paired.number(parallel, 1, 10**12)
    paired.number(assignments_per_interval, 1)
    paired.number(churn_bps, 0, 10_000)
    assignments = ceildiv(registered, seats)
    replacements = ceildiv(registered * churn_bps, 10_000)
    required = assignments + ceildiv(replacements, seats)
    return {"registered": registered, "seat_assignments_minimum": assignments,
            "projected_replacements": replacements, "projected_rotation_waves": ceildiv(required, parallel),
            "assignment_budget_sufficient": required <= assignments_per_interval, "active_observed": 0,
            "scope": "Planning minimum only, no running service or certified duty inferred"}


def coverage():
    runs = []
    for churn in (0, 100, 1000):
        rows = [enrollment(n, seats=13, parallel=32, assignments_per_interval=800, churn_bps=churn)
                for n in (1, 10_000, 100_000, 10**9, 10**12)]
        fits = [r["registered"] for r in rows if r["assignment_budget_sufficient"]]
        runs.append({"churn_bps": churn, "rows": rows, "last_feasible_registered_count": max(fits)})
    return {"mode": "disjoint model only", "parallel": 32, "seats": 13, "assignments_per_interval": 800,
            "sweeps": runs, "live_capacity_established": False}


def productivity(population, *, slots, review_slots, seed, explicit=False):
    """A synthetic one-step market. Separate reviewers are not suppliers.

    Earlier proposals take the first available production and review slots.
    Every fifth proposal fails the fixed oracle. Every fourth uses
    an existing tool. The compact implementation counts exact residue classes.
    """
    paired.number(population, 1, 10**78 - 1)
    paired.number(slots, 0, population)
    paired.number(review_slots, 0, population)
    paired.number(seed)
    reviewed = min(slots, review_slots)
    if explicit:
        require(population <= 10_000, "individual oracle budget")
        failed = reused = 0
        for i in range(population):
            if i < slots and (i + seed) % 4 == 0:
                reused += 1
            if i < reviewed and (i + seed) % 5 == 0:
                failed += 1
    else:
        def multiples(length, mod):
            return (length + seed - 1) // mod - (seed - 1) // mod
        failed = multiples(reviewed, 5)
        reused = multiples(slots, 4)
    accepted = reviewed - failed
    pending = slots - reviewed
    uncommissioned = population - slots
    require(accepted + failed + pending + uncommissioned == population, "unaccounted proposals")
    return {"proposed": population, "accepted": accepted, "failed": failed, "pending": pending,
            "uncommissioned": uncommissioned, "reused": reused, "toy_cost": 3 * slots - reused + reviewed}


def simulation():
    model = layout(POPULATION, 80, 100, 100_000)
    for g in model["groups"]:
        for i in (g["first"], g["first"] + g["count"] - 1):
            require(identify(model, *locate(model, i)) == i, "address round-trip failed")
    for seed in (1, 13, 29, 71):
        options = dict(seed=seed, slots=911, review_slots=799)
        require(productivity(1024, **options) == productivity(1024, explicit=True, **options),
                "explicit and compressed oracle mismatch")
    return {"scope": "Logical identities with synthetic service rates and a toy review oracle",
            "layout": model, "oracle_seeds": [1, 13, 29, 71],
            "toy_delivery": productivity(POPULATION, slots=9 * 10**13, review_slots=8 * 10**13, seed=71)}


def _pinned(path, expected):
    blob = read_bounded(path, 1024 * 1024)
    require(sha256(blob) == expected, f"archived input differs: {path.name}")
    return blob


def archived():
    """Run the retained Node reference and the independent four-region Python audit."""
    from .superiority.atlas import audit
    evidence = HERE.parent / "docs" / "evidence"
    report = evidence / "civilization-100t" / "model-results.json"
    model = json.loads(_pinned(report, MODEL_PIN))
    runner = HERE / "civilization_100t.mjs"
    _pinned(runner, "2dca74d149ba76f434f3cdca3fa1ed328f21873828165f3a72e5da102bf3a047")
    _pinned(HERE / "civilization_100t_workbench" / "model.mjs",
            "c5f1979ec39ac0c26f0d595c7c5f9358f37a40d151a2bf221204a80907bcf2b9")
    subprocess.run(["node", "--max-old-space-size=128", str(runner), "--verify", str(report)],
                   check=True, stdout=subprocess.PIPE, timeout=90)
    scenarios = model["scenarios"]
    counts = Counter()
    for case in scenarios:
        values = {k: int(v) for k, v in case["totals"].items()}
        refused = values["localRefused"] + values["remoteRefused"]
        require(values["offered"] == values["localDone"] + values["remoteDone"] + values["pending"] + refused,
                "archived conservation failure")
        counts.update(cases=1, cases_100t=int(case["population"]) == POPULATION,
                      refusals=refused > 0, pending=values["pending"] > 0)
    frozen = read_bounded(evidence / "population-atlas" / "results.json", 1024 * 1024)
    atlas = audit(frozen)
    data = json.loads(frozen)
    atlas["service_counts"] = dict(Counter(row[data["columns"].index("service_verdict")] for row in data["rows"]))
    _pinned(HERE / "superiority" / "contract.json",
            "df599c9191a34d61c60bd2216ee2f12546f5261b422128ea36547be93c6d5ad3")
    _pinned(HERE.parent / "docs" / "SOVEREIGN-SUPERIORITY.md",
            "cf292084ea8546f4a006163936acf8ef2151b1dc1680f89fe1b839a9bd38e591")
    return {"model_sha256": MODEL_PIN, "traffic": dict(counts), "atlas": atlas,
            "historical_only": {"eight_shard_cost_claim": "FAIL", "prague_messages": 56,
                                "geth_roots": 45, "new_ethereum_trial": False},
            "individual_oracle_transitions": model["oracle"]["transitions"],
            "settlement": model["settlements"]["final"]}


def run(*, archive=False):
    example = paired.example()
    result = {"schema": "sovereign.civilization-trials.v1", "production_authorized": False,
              "population": coverage(), "simulation": simulation(), "delayed": rehearse(),
              "comparison": {"synthetic": True, "result": paired.assess(example["plan"],
                              paired.digest(example["plan"]), example["pairs"])}}
    if archive:
        result["archive"] = archived()
    return portable(result)


def main():
    parser = ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("run").add_argument("--archive", action="store_true", help="source tree and Node 22+")
    commands.add_parser("example", help="synthetic paired example including canonical plan pin")
    comparison = commands.add_parser("compare", help="evaluate declared measurements against a separate plan pin")
    comparison.add_argument("file", type=Path)
    comparison.add_argument("plan_sha256")
    population = commands.add_parser("population", help="require native duty proofs and lifecycle digest")
    for field in ("plan", "report", "observations", "lifecycle", "archive", "witness_policy", "witness_bundle"):
        population.add_argument(field, type=Path)
    population.add_argument("--plan-sha256", required=True)
    population.add_argument("--report-sha256", required=True)
    population.add_argument("--seal-format", choices=("native", "node-store", "component"), default="native")
    args = parser.parse_args()
    try:
        if args.action == "run":
            result = run(archive=args.archive)
        elif args.action == "example":
            result = paired.example()
            result["plan_sha256"] = paired.digest(result["plan"])
        elif args.action == "compare":
            record = codec.loads(read_bounded(args.file, codec.MAX_BYTES))
            paired.fields(record, {"plan", "pairs", "plan_sha256"})
            require(record["plan_sha256"] == args.plan_sha256, "plan pin differs")
            result = paired.assess(record["plan"], args.plan_sha256, record["pairs"])
        else:
            from .validator_population_evidence import verify
            raw = read_bounded(args.report, codec.MAX_BYTES)
            require(sha256(raw) == args.report_sha256, "report differs")
            report = codec.loads(raw)
            lifecycle = sha256(read_bounded(args.lifecycle, codec.MAX_BYTES))
            require(lifecycle == report["evidence"]["independent_lifecycle_rehearsal"],
                    "separate lifecycle receipt differs")
            result = verify(args.plan, args.plan_sha256, args.report, args.report_sha256, args.observations,
                            certificates=(args.archive, args.seal_format, args.witness_policy,
                                          args.witness_bundle, int(time())))
            result["lifecycle_sha256"] = lifecycle
        print(codec.canonical(portable(result)).decode("ascii"))
    except (OSError, KeyError, ValueError, TypeError, subprocess.SubprocessError) as exc:
        parser.exit(2, f"{exc}\n")


if __name__ == "__main__":
    main()
