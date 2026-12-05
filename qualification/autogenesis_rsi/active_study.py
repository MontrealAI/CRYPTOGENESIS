"""Freeze, construct and separately review an active passive-assurance campaign."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import resource
import shutil
from tempfile import TemporaryDirectory, TemporaryFile
from time import perf_counter_ns

from cryptogenesis.sovereign_pq import Sandbox, export_network_filter


DIRECTORY = Path(__file__).resolve().parent
PLANNER = DIRECTORY / "active_planner.py"
CONTRACT = DIRECTORY / "active_contract.json"
FIELDS, WORLDS = 5, 32
EXPECTED_ARMS = ("G0", "G1", "specialist", "ordinary-reuse", "myopic-value", "G2")


def encoded(data):
    return (json.dumps(data, indent=2, sort_keys=True) + "\n").encode()


def digest(raw):
    return sha256(raw).hexdigest()


def read(path, expected=None):
    with path.open("rb") as stream:
        raw = stream.read(256 * 1024 + 1)
    if len(raw) > 256 * 1024 or (expected is not None and digest(raw) != expected):
        raise ValueError(f"bounded or pinned input differs: {path.name}")
    return json.loads(raw), digest(raw)


def write(path, data):
    raw = encoded(data)
    with path.open("xb") as stream:
        stream.write(raw)
    return digest(raw)


def freeze(public, expected_public, expected_withheld, output):
    _, public_hash = read(public, expected_public)
    if len(expected_withheld) != 64 or any(ch not in "0123456789abcdef" for ch in expected_withheld):
        raise ValueError("invalid withheld commitment")
    output.mkdir(parents=True, exist_ok=False)
    return write(output / "freeze.json", {
        "public_sha256": public_hash, "withheld_sha256": expected_withheld,
        "source": {path.name: digest(path.read_bytes()) for path in (PLANNER, CONTRACT, Path(__file__))},
    })


def validate_cells(public, withheld):
    cells, sealed = public["cells"], {cell["id"]: cell for cell in withheld["cells"]}
    if (set(public) != {"cells"} or set(withheld) != {"cells"} or len(sealed) != len(cells)
            or len(sealed) != len(withheld["cells"]) or {c["id"] for c in cells} != set(sealed)
            or not 12 <= len(cells) <= 24):
        raise ValueError("candidate and withheld cell populations differ")
    for cell in cells:
        if set(cell) != {"id", "phase", "description", "fields", "costs", "development", "calibration", "nominations"}:
            raise ValueError("unsupported public cell fields")
        fields, costs, nominations = cell["fields"], cell["costs"], cell["nominations"]
        if (len(fields) != FIELDS or len(set(fields)) != FIELDS or any(type(x) is not str for x in fields)
                or len(costs) != FIELDS or any(type(n) is not int or not 1 <= n <= 4 for n in costs)
                or cell["phase"] not in ("initial", "successor") or len(nominations) != 3
                or any(not recipe or len(set(recipe)) != len(recipe)
                       or any(type(x) is not int or not 0 <= x < FIELDS for x in recipe) for recipe in nominations)):
            raise ValueError("invalid evidence vocabulary or acquisition costs")
        truth, holdout = (sealed[cell["id"]][key] for key in ("oracle", "holdout"))
        development = cell["development"]
        worlds = [row["world"] for row in development] + cell["calibration"] + holdout
        if (any(type(x) is not int for x in worlds) or sorted(worlds) != list(range(WORLDS))
                or not 6 <= len(development) <= 10 or not 6 <= len(cell["calibration"]) <= 10
                or len(truth) != WORLDS or any(type(label) is not bool for label in truth)
                or any(set(row) != {"world", "accept"} or truth[row["world"]] is not row["accept"]
                       for row in development)):
            raise ValueError("development, acquisition and review worlds must be disjoint and consistent")
        if any(truth[w] and not truth[w | (1 << i)] for w in range(WORLDS) for i in range(FIELDS)):
            raise ValueError("withheld oracle violates the declared monotone scope")
    if any(sum(cell["phase"] == phase for cell in cells) < 6 for phase in ("initial", "successor")):
        raise ValueError("need independently chosen initial and successor requirements")
    return cells, sealed


def require_probe(world, allowed, history):
    if type(world) is not int or world not in allowed or any(row["world"] == world for row in history):
        raise ValueError("calibration request is repeated or outside the public acquisition set")


def construct(cells, teacher, arm, contract, inheritance):
    """The planner sees only public dossiers and the labels it has paid to acquire."""
    history = {cell["id"]: [] for cell in cells}
    runs = []
    budget, limit, price = (contract[key] for key in (
        "acquisition_budget_per_decision", "calibration_budget_per_cell", "cost_per_calibration"))
    with TemporaryDirectory(prefix="passive-active-") as work, TemporaryFile() as policy:
        workspace = Path(work)
        shutil.copyfile(PLANNER, workspace / PLANNER.name)
        export_network_filter(policy.fileno())
        sandbox = Sandbox(workspace, policy, read_only_workspace=True)
        start = perf_counter_ns()
        sandbox.probe()
        probe_wall = perf_counter_ns() - start

        def invoke(steps, final):
            payload = encoded({"cells": cells, "arm": arm, "history": history, "budget": budget,
                               "steps": steps, "calibration_cost": price, "final": final,
                               "inheritance": inheritance})
            (workspace / "dossier.json").write_bytes(payload)
            start = perf_counter_ns()
            raw = sandbox.run(".", ["python3", "-IB", PLANNER.name], timeout=30)
            elapsed = perf_counter_ns() - start
            response = json.loads(raw)
            results = response.pop("results")
            runs.append({**response, "isolated_wall_ns": elapsed, "input_bytes": len(payload),
                         "output_bytes": len(raw.encode()), "input_sha256": digest(payload),
                         "output_sha256": digest(raw.encode())})
            if results.keys() != history.keys():
                raise ValueError("planner returned a different cell population")
            return results

        if arm not in ("G0", "G1"):
            for remaining in range(limit, 0, -1):
                requests = invoke(remaining, False)
                changed = False
                for cell in cells:
                    ident = cell["id"]
                    request = requests[ident]
                    if set(request) != {"probe"}:
                        raise ValueError("invalid calibration proposal")
                    world = request["probe"]
                    if world is not None:
                        require_probe(world, cell["calibration"], history[ident])
                        history[ident].append({"world": world, "accept": teacher[ident][world]})
                        changed = True
                if not changed:
                    break
        programs = invoke(0, True)
    return {"history": history, "programs": programs, "worker_runs": runs, "probe_wall_ns": probe_wall}


def certifies(arm, label, observed, true_bits, training):
    """Independent partial-evidence rules without importing the plan constructor."""
    if arm == "G0" or label is None:
        return True
    if arm == "specialist":
        rules = [rule for rule in range(WORLDS) if all(
            (row["world"] & rule == rule) is row["accept"] for row in training)]
        if not rules:
            return False
        known_false = observed ^ true_bits
        return all(rule & true_bits == rule if label else rule & known_false for rule in rules)
    if label:
        return any(row["accept"] and row["world"] & true_bits == row["world"] for row in training)
    maximal = true_bits | ((WORLDS - 1) ^ observed)
    return any(not row["accept"] and row["world"] & maximal == maximal for row in training)


def execute(tree, world, cell, budget, arm, training):
    observed = true_bits = spent = 0
    while True:
        if type(tree) is not dict:
            raise ValueError("malformed acquired decision")
        if set(tree) == {"label"}:
            label = tree["label"]
            if (label is not None and type(label) is not bool
                    or not certifies(arm, label, observed, true_bits, training)):
                raise ValueError("definitive label without a qualifying evidence boundary")
            return label, spent
        if set(tree) != {"field", "zero", "one"}:
            raise ValueError("unbound acquisition or unsupported output")
        field = tree["field"]
        if type(field) is not int or not 0 <= field < FIELDS or observed & (1 << field):
            raise ValueError("invalid or repeat evidence acquisition")
        spent += cell["costs"][field]
        if spent > budget:
            raise ValueError("observation budget exceeded")
        bit = 1 << field
        observed |= bit
        true_bits |= world & bit
        tree = tree["one" if world & bit else "zero"]


def review(cells, sealed, arm, result, contract):
    rows = []
    for cell in cells:
        ident = cell["id"]
        history = result["history"][ident]
        program = result["programs"][ident]
        if set(program) != {"tree"}:
            raise ValueError("unbound compiled result")
        training = [*cell["development"], *history]
        outcomes = [execute(program["tree"], world, cell, contract["acquisition_budget_per_decision"],
                            arm, training) for world in range(WORLDS)]
        held = sealed[ident]
        answers = [{"world": world, "expected": held["oracle"][world], "verdict": outcomes[world][0],
                    "units": outcomes[world][1]} for world in held["holdout"]]
        rows.append({"id": ident, "answers": answers, "calibration": history})
    answers = [answer for row in rows for answer in row["answers"]]
    correct = sum(x["verdict"] is x["expected"] for x in answers)
    errors = sum(x["verdict"] is not None and x["verdict"] is not x["expected"] for x in answers)
    return {"correct": correct, "errors": errors, "abstentions": len(answers) - correct - errors,
            "cases": len(answers), "units": sum(x["units"] for x in answers) +
            contract["cost_per_calibration"] * sum(len(row["calibration"]) for row in rows), "cells": rows}


def controls():
    cell = {"costs": (4, 2, 1, 1, 1)}
    leaf = {"label": None}
    cases = (
        lambda: execute({"field": 5, "zero": leaf, "one": leaf}, 0, cell, 4, "G1", []),
        lambda: execute({"label": True}, 0, cell, 4, "G1", []),
        lambda: execute({"field": 0, "one": leaf, "zero": {"field": 1, "zero": leaf, "one": leaf}},
                        0, cell, 4, "G1", []),
        lambda: require_probe(9, (3, 5), []),
        lambda: require_probe(3, (3, 5), [{"world": 3, "accept": False}]),
    )
    rejected = 0
    for case in cases:
        try:
            case()
        except ValueError:
            rejected += 1
    if rejected != len(cases):
        raise ValueError("an adverse evidence control was accepted")
    return rejected


def improve(left, right, points):
    return (left["correct"] - right["correct"]) * 10_000 >= left["cases"] * points


def run(public_path, withheld_path, output):
    began = perf_counter_ns()
    freeze_info, freeze_hash = read(output / "freeze.json")
    for path in (PLANNER, CONTRACT, Path(__file__)):
        if digest(path.read_bytes()) != freeze_info["source"][path.name]:
            raise ValueError("planner, scope or independent reviewer changed after freeze")
    public, _ = read(public_path, freeze_info["public_sha256"])
    withheld, _ = read(withheld_path, freeze_info["withheld_sha256"])
    cells, sealed = validate_cells(public, withheld)
    contract, _ = read(CONTRACT)
    if set(EXPECTED_ARMS) != set(contract["arms"]):
        raise ValueError("active comparison roster changed")
    receipt, inheritance, total_cost = {}, None, []
    points = contract["required_improvement_basis_points"]
    for phase in ("initial", "successor"):
        subset = [cell for cell in cells if cell["phase"] == phase]
        teacher = {cell["id"]: {world: sealed[cell["id"]]["oracle"][world] for world in cell["calibration"]}
                   for cell in subset}
        # Commit all held-out policies before sending any of them to review.
        plans = {arm: construct(subset, teacher, arm, contract, inheritance) for arm in EXPECTED_ARMS}
        plan_hash = write(output / f"{phase}-programs.json", plans)
        scored = {arm: review(subset, sealed, arm, plan, contract) for arm, plan in plans.items()}
        score_hash = write(output / f"{phase}-review.json", scored)
        total_cost.extend(run for plan in plans.values() for run in plan["worker_runs"])
        receipt[phase] = {"programs_sha256": plan_hash, "review_sha256": score_hash,
                          "arms": {arm: {k: v for k, v in row.items() if k != "cells"}
                                   for arm, row in scored.items()}}
        if phase == "initial":
            good = improve(scored["G1"], scored["G0"], points) and scored["G1"]["errors"] <= scored["G0"]["errors"]
            inheritance = {"planner_sha256": freeze_info["source"][PLANNER.name], "initial_review_sha256": score_hash,
                           "accepted_initial_improvement": good}
            receipt[phase]["inheritance_sha256"] = write(output / "inherited-compiler.json", inheritance)
    successor = receipt["successor"]["arms"]
    conventional = {arm: successor[arm] for arm in contract["strong_comparators"]}
    strongest = max(conventional, key=lambda k: (conventional[k]["correct"], -conventional[k]["errors"],
                                                 -conventional[k]["units"]))
    candidate, comparator = successor["G2"], successor[strongest]
    accepted = (inheritance["accepted_initial_improvement"] and improve(candidate, comparator, points)
                and candidate["errors"] <= min(arm["errors"] for arm in conventional.values())
                and candidate["units"] * comparator["correct"] <= comparator["units"] * candidate["correct"])
    observed = resource.getrusage(resource.RUSAGE_SELF)
    result = {"scope": contract["scope"], "status": "PASS" if accepted else "FAIL", "freeze_sha256": freeze_hash,
              "strongest_conventional": strongest, "phases": receipt, "initial_inheritance": inheritance,
              "adverse_controls_rejected": controls(), "production_authority": False,
              "execution": {"worker_invocations": len(total_cost),
                            "worker_cpu_ns": sum(run["cpu_ns"] for run in total_cost),
                            "worker_peak_rss_kib": max(run["peak_rss_kib"] for run in total_cost),
                            "controller_peak_rss_kib": observed.ru_maxrss,
                            "controller_cpu_ns": round((observed.ru_utime + observed.ru_stime) * 1e9),
                            "elapsed_wall_ns": perf_counter_ns() - began,
                            "scope": "Observed campaign execution only. Engineering, agent service, electricity and external assurance are unpriced."}}
    write(output / "result.json", result)
    return result


def main():
    cli = ArgumentParser(description=__doc__)
    actions = cli.add_subparsers(dest="action", required=True)
    freeze_cli = actions.add_parser("freeze")
    freeze_cli.add_argument("--public-sha256", required=True)
    freeze_cli.add_argument("--withheld-sha256", required=True)
    run_cli = actions.add_parser("run")
    run_cli.add_argument("--withheld", type=Path, required=True)
    for subparser in (freeze_cli, run_cli):
        subparser.add_argument("--public", type=Path, required=True)
        subparser.add_argument("--output", type=Path, required=True)
    args = cli.parse_args()
    if args.action == "freeze":
        print(freeze(args.public, args.public_sha256, args.withheld_sha256, args.output))
    else:
        print(run(args.public, args.withheld, args.output)["status"])


if __name__ == "__main__":
    main()
