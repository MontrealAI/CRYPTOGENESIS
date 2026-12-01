"""Construct a small contingent label-acquisition experiment over passive public receipt records."""

from argparse import ArgumentParser
import json
from pathlib import Path

from cryptogenesis import evidence_binding as binding
from cryptogenesis.research_storage import read_bounded, sha256


METHODS = ("first", "one-step", "two-step")


def examine(task, probes, budget, method):
    """Optimize the number of classified proposals under the worst permitted oracle answers."""
    binding.validate(task)
    if task["queries"] or not 1 <= budget <= 2 or method not in METHODS:
        raise ValueError("expected empty queries, an authorized method and one or two labels")
    if type(probes) is not list or len(probes) > 12 or max(len(task[k]) for k in ("positive", "negative")) + budget > 128:
        raise ValueError("acquisition bounds exceeded")
    unique = set()
    keys = {k for row in task["positive"] + task["negative"] for k in row}
    for row in probes:
        binding.validate_row(row)
        sig = json.dumps(row, sort_keys=True, ensure_ascii=True, separators=(",", ":"))
        if sig in unique:
            raise ValueError("duplicate acquisition question")
        unique.add(sig)
        keys.update(row)
    if len(keys) > 32:
        raise ValueError("potential training vocabulary exceeds the construction envelope")
    return build_experiment(task, list(enumerate(probes)), budget if method == "two-step" else 1, method == "first")


def build_experiment(task, pool, depth, first):
    program = binding.compile_task(task, "compressed")
    inconsistent_training = [] in program["reject_training_negatives"]
    undecided = [(key, r) for key, r in pool if binding.decide(program, r) == "undetermined"]
    resolved = len(pool) - len(undecided)
    if inconsistent_training or not depth or not undecided:
        return {"probe": None, "guaranteed_decisions": resolved, "followup": {}}
    if first:
        return {"probe": undecided[0][0], "guaranteed_decisions": None, "followup": {}}
    winner = None
    for key, row in undecided:
        others = [(i, r) for i, r in pool if i != key]
        branches = {}
        for label in ("positive", "negative"):
            train = {**task, label: [*task[label], row]}
            branches[label] = build_experiment(train, others, depth - 1, False)
        guarantee = 1 + min(plan["guaranteed_decisions"] for plan in branches.values())
        if winner is None or guarantee > winner["guaranteed_decisions"]:
            winner = {"probe": key, "guaranteed_decisions": guarantee, "followup": branches}
    return winner


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--expected-sha256", required=True)
    parser.add_argument("--method", choices=METHODS, required=True)
    parser.add_argument("--budget", type=int, choices=(1, 2), required=True)
    args = parser.parse_args(argv)
    try:
        raw = read_bounded(args.input, binding.MAX_INPUT)
        if sha256(raw) != args.expected_sha256:
            raise ValueError("wrong acquisition experiment commitment")
        case = json.loads(raw.decode("utf-8"), object_pairs_hook=binding.unique)
        if type(case) is not dict or set(case) != {"task", "probes"}:
            raise ValueError("invalid acquisition experiment")
        plan = examine(case["task"], case["probes"], args.budget, args.method)
    except (OSError, ValueError, RecursionError) as error:
        parser.exit(1, f"receipt acquisition: {error}\n")
    print(json.dumps({"probe": plan["probe"]}))


if __name__ == "__main__":
    main()
