"""Disclose one bounded oracle answer at a time to separately mounted acquisition engines."""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from qualification.evolution_probe_cases import build, commitment
from qualification.evolution_receipt_cases import canonical
from qualification.evolution_receipt_review import command
from qualification.readiness_gate import METER, _phase

ROOT = Path(__file__).resolve().parents[1]
METHODS = ("no-query", "first", "one-step", "two-step", "exact-conventional")


def execute(root, file, case, method, *, last, budget, direct):
    raw = canonical(case)
    file.write_bytes(raw)
    pin = sha256(raw).hexdigest()
    if method == "exact-conventional" and not last:
        params = []
        for filename in ("evolution_query_control.py", "evolution_binding_control.py"):
            params += ["--ro-bind", str(ROOT / "qualification" / filename), "/code/qualification/" + filename]
        entry = ["-m", "qualification.evolution_query_control"]
    elif method == "blind-frontier" and not last:
        params = ["--ro-bind", str(direct), "/direct.py"]
        entry = ["/direct.py", "--budget", str(budget)]
    else:
        params = ["--ro-bind", str(root / "cryptogenesis"), "/code/cryptogenesis"]
        if last:
            entry = ["-m", "cryptogenesis.evidence_binding", "--arm", "exact"]
        else:
            params += ["--ro-bind", str(root / "qualification/evolution_acquisition.py"),
                       "/code/qualification/evolution_acquisition.py"]
            entry = ["-m", "qualification.evolution_acquisition", "--method", method, "--budget", str(budget)]
    result, cost = _phase([*command(file), *params, "--chdir", "/code", "/usr/bin/python3", "-sB", "-c", METER,
                           *entry, "--input", "/case.json", "--expected-sha256", pin])
    return result, {"input_sha256": pin, "meters": cost}


def run_case(case, method, file, root, direct):
    task = {**case["task"]}
    pool = list(enumerate(case["probes"]))
    calls = []
    questions = []
    if method != "no-query":
        for budget in (2, 1):
            public = {"task": task, "probes": [row for _, row in pool]}
            result, meter = execute(root, file, public, method, last=False, budget=budget, direct=direct)
            calls.append(meter)
            if set(result) != {"probe"}:
                raise ValueError("selector must emit a probe index or null")
            choice = result["probe"]
            if choice is None:
                break
            if type(choice) is not int or not 0 <= choice < len(pool):
                raise ValueError("invalid probe index")
            index, sample = pool.pop(choice)
            oracle = case["probe_truth"][index]
            label = "positive" if oracle else "negative"
            task[label] = [*task[label], sample]
            questions.append({"original_probe_index": index, "answer": oracle})
    confirmation, meter = execute(root, file, {**task, "queries": case["queries"]}, method,
                                  last=True, budget=0, direct=direct)
    calls.append(meter)
    decisions = confirmation["decisions"]
    counts = Counter()
    for decision, truth in zip(decisions, case["query_truth"], strict=True):
        if decision == "undetermined":
            counts["abstained"] += 1
        elif decision in ("consistent", "inconsistent"):
            if (decision == "consistent") == truth:
                counts["correct"] += 1
            else:
                counts["wrong"] += 1
                counts["false_consistent" if decision == "consistent" else "false_inconsistent"] += 1
        else:
            raise ValueError("invalid final confirmation")
    return {"questions": questions, "decisions": decisions, "scores": dict(counts), "processes": calls}


def qualify(root, direct):
    cases, _ = build()
    freeze = json.loads((ROOT / "qualification/evolution_probe_holdout_freeze.json").read_bytes())
    if freeze != commitment():
        raise ValueError("question-acquisition data or oracle differs from independent commitment")
    arms = [*METHODS, *(["blind-frontier"] if direct else [])]
    runs = []
    for repeat in (0, 1):
        evidence = {}
        with TemporaryDirectory() as tmp:
            tmpfile = Path(tmp) / "public.json"
            for idx, (name, case) in enumerate(cases.items()):
                mid = idx % len(arms)
                order = arms[mid:] + arms[:mid]
                for method in reversed(order) if repeat else order:
                    record = run_case(case, method, tmpfile, root, direct)
                    evidence.setdefault(method, {})[name] = record
        aggregate = {}
        for method, data in evidence.items():
            metrics = Counter(correct=0, wrong=0, false_consistent=0, false_inconsistent=0, abstained=0, questions=0)
            times = Counter()
            peak = 0
            for record in data.values():
                metrics.update(record["scores"])
                metrics["questions"] += len(record["questions"])
                for row in record["processes"]:
                    peak = max(peak, row["meters"]["payload_max_rss_kib"])
                    for clock in ("elapsed_ns", "launcher_visible_cpu_ns", "payload_cpu_ns"):
                        times[clock] += row["meters"][clock]
            aggregate[method] = {**metrics, **times, "peak_rss_kib": peak}
        runs.append({"by_case": evidence, "aggregate": aggregate})
    return {"schema": "cryptogenesis.evolution-acquisition-independent.v1", "freeze": freeze,
            "runs": runs, "direct_method_sha256": sha256(direct.read_bytes()).hexdigest() if direct else None,
            "engine_sha256": sha256((root / "qualification/evolution_acquisition.py").read_bytes()).hexdigest(),
            "exact_query_control_sha256": sha256((ROOT / "qualification/evolution_query_control.py").read_bytes()).hexdigest(),
            "reviewer_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
            "oracle": "Same reviewer-labeled finite examples and two-question limit for all active arms. The known-schema oracle has direct access to the enrolled domain rules and the acquisition arms do not.",
            "cost_scope": {"measured": ["evaluator-bounded selector and classifier CPU", "elapsed", "RSS", "oracle calls"],
                           "unmetered": {"model_inference": None, "human_oracle_cost": None, "construction": None,
                                        "retention": None, "maintenance": None, "failed_development_attempt_cost": None}},
            "authority": "passive research decisions over public record projections"}


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("--candidate-root", type=Path, required=True)
    p.add_argument("--direct-selector", type=Path)
    args = p.parse_args()
    result = qualify(args.candidate_root.resolve(), args.direct_selector.resolve() if args.direct_selector else None)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
