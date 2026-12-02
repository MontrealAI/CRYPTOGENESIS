"""Evaluate the missing-observation constructor on two genuine public sources."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from secrets import randbits
from tempfile import TemporaryDirectory

from cryptogenesis.codec import canonical
from qualification.observation_frontier import sources

from . import constructor, domains, isolated

CONTRACT = isolated.HERE / "ambiguity-contract.json"
MODULES = ("cryptogenesis/codec.py", "qualification/verification_lab/constructor.py",
           "qualification/verification_lab/ambiguity.py")


def _ask(task, catalogue, budget, strategy):
    with TemporaryDirectory(prefix="verification-probe-planner-") as folder:
        root = Path(folder)
        isolated._files(root, MODULES)
        (root / "authorized.json").write_bytes(canonical({
            "task": task, "catalogue": catalogue, "budget": budget, "strategy": strategy,
        }))
        result, elapsed = isolated._run(root, ["-m", "qualification.verification_lab.ambiguity",
                                               "authorized.json"], probe=True)
    return {**result, "worker_wall_ns": elapsed}


def _evaluate(task, reference, initial, probe_ids, heldout, budgets, strategy):
    attempts, acquired = [], []
    dossier = {"features": task["features"], "choices": task["choices"], "examples": [
        [task["rows"][i], reference[i]] for i in initial
    ]}
    remaining = sorted(probe_ids)
    while True:
        decision = _ask(dossier, [[i, task["rows"][i]] for i in remaining],
                        budgets["maximum_construction_candidates"], strategy)
        attempts.append(decision)
        if decision["action"] != "observe" or len(acquired) == budgets["additional_oracle_observations"]:
            break
        index = decision["index"]
        if index not in remaining or index in heldout:
            raise ValueError("constructor nominated a withheld or unauthorized position")
        value = reference[index]
        predictions = dict(decision["predictions"])
        if strategy == "minimax" and (len(predictions) < 2 or value not in predictions):
            raise ValueError("constructed probe lacks a viable independent outcome")
        remaining.remove(index)
        acquired.append({"row": index, "observed": value})
        dossier["examples"].append([task["rows"][index], value])
    program = decision["program"]
    correct = None
    if program is not None:
        constructor.validate(program, task["features"], task["choices"])
        correct = sum(constructor.evaluate(program, task["rows"][i]) == reference[i] for i in heldout)
    return {"strategy": strategy, "program": program, "correct": correct, "cases": len(heldout),
            "acquired": acquired, "attempts": attempts,
            "constructor_candidates_examined": sum(item["candidates"] for item in attempts)}


def _original_data(domain):
    if domain == "history":
        rows, _ = domains.history_rows()
        reference, receipt = domains.exact("history")
        initial = [i for i, r in enumerate(rows) if r["balance_before"] == r["balance_after"]]
    elif domain == "proof":
        rows, _ = domains.proof_rows()
        records, receipt = sources.proof(reference=True)
        names = sorted(name for name in records if name.startswith("statement/"))
        reference = [int(records[name]["part"] == "papers2to4") for name in names]
        initial = [i for i, r in enumerate(rows) if r["partition"] == "paper1"]
    else:
        raise ValueError("unsupported original probe source")
    return {"features": domains.FEATURES[domain], "choices": domains.CHOICES[domain], "rows": rows}, reference, initial, receipt


def _study(domain, seed, budgets):
    task, reference, eligible, receipt = _original_data(domain)
    initial = eligible[:budgets["eligible_training_examples"]]
    candidates = [i for i in range(len(reference)) if i not in initial]
    Random(seed).shuffle(candidates)
    holdout = len(candidates) // 3
    heldout = sorted(candidates[:holdout])
    probes = candidates[holdout:holdout + budgets["maximum_probe_rows"]]
    results = {strategy: _evaluate(task, reference, initial, probes, heldout, budgets, strategy)
               for strategy in ("first", "ordered", "minimax")}
    exact = {"correct": len(heldout), "cases": len(heldout), "qualification": "independently-replayed-originals"}
    return {"calibration": initial, "authorized_probes": sorted(probes), "holdout_positions": heldout,
            "source": receipt, "results": {**results, "direct_exact_source": exact}}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seed", type=int)
    args = parser.parse_args()
    raw = CONTRACT.read_bytes()
    contract = json.loads(raw)
    seed = randbits(64) if args.seed is None else args.seed
    report = {"schema": "cryptogenesis.verification-lab.ambiguity-results.v1", "seed": str(seed),
            "contract_sha256": sha256(raw).hexdigest(),
            "domains": {name: _study(name, seed + i, contract["budgets"])
                        for i, name in enumerate(("history", "proof"))},
            "autonomous_rsi_established": False}
    with args.output.open("x", encoding="ascii") as output:
        print(json.dumps(report, indent=2, sort_keys=True), file=output)


if __name__ == "__main__":
    main()
