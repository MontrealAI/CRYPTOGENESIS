"""Detached, frozen-answer review of read-only evidence-binding instruments."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import subprocess
import tempfile
from time import perf_counter_ns, process_time_ns

from qualification.evolution_receipt_cases import build, canonical, commitment
from qualification.readiness_gate import METER, _isolation, _phase

ROOT = Path(__file__).resolve().parents[1]
FREEZE = ROOT / "qualification/evolution_receipt_holdout_freeze.json"
DECISIONS = {"consistent", "inconsistent", "undetermined"}


def literal_oracle(case):
    """Exhaust all conjunctive hypotheses on this small, independently chosen set."""
    positives = case["positive"]
    first = positives[0]
    tests = []
    for name, initial in first.items():
        tests.append(lambda row, k=name: k in row)
        tests.append(lambda row, k=name, v=initial: type(row.get(k)) is type(v) and row[k] == v)
    for left, right in combinations(first, 2):
        tests.append(lambda row, a=left, b=right: a in row and b in row
                     and type(row[a]) is type(row[b]) and row[a] == row[b])
    tests = [test for test in tests if all(test(row) for row in positives)]
    if len(tests) > 16:
        raise ValueError("the independent literal comparator is bounded to 16 positive atoms")
    queries = case["queries"]
    answers = [set() for _ in queries]
    for size in range(len(tests) + 1):
        for hypothesis in combinations(tests, size):
            if any(all(test(row) for test in hypothesis) for row in case["negative"]):
                continue
            for row, result in zip(queries, answers, strict=True):
                result.add(all(test(row) for test in hypothesis))
    return ["consistent" if values == {True} else "inconsistent" if values == {False}
            else "undetermined" for values in answers]


def accept(result, expected):
    if not isinstance(result, dict) or set(result) != {"decisions"}:
        return False
    decisions = result["decisions"]
    return (isinstance(decisions, list) and all(type(x) is str and x in DECISIONS for x in decisions)
            and decisions == expected)


def negative_replay(expected):
    others = next(iter(sorted(DECISIONS.difference({expected[0]}))))
    forged = [None, {"decisions": []}, {"decisions": expected[1:]}, {"decisions": [True, *expected[1:]]},
              {"decisions": [others, *expected[1:]]}, {"decisions": expected, "qualified": True},
              {"decisions": expected + [expected[0]]}]
    if any(accept(x, expected) for x in forged):
        raise ValueError("passive evaluator accepted an invalid result")
    return len(forged)


def command(case):
    # Expose source and one passive input. The evaluator, answer file, user home,
    # deployment artifacts, evidence and other case files are outside the namespace.
    args = ["unshare", "--user", "--map-root-user", "--net", "bwrap", "--unshare-all",
            "--share-net", "--die-with-parent", "--new-session", "--clearenv", "--setenv",
            "PATH", "/usr/bin:/bin", "--tmpfs", "/tmp", "--dev", "/dev", "--proc", "/proc"]
    for path in ("/usr", "/lib", "/lib64", "/etc/ld.so.cache"):
        if Path(path).exists():
            args += ["--ro-bind", path, path]
    args += ["--dir", "/code", "--ro-bind", str(case), "/case.json"]
    return args


def qualify(root, direct=None):
    if json.loads(FREEZE.read_bytes()) != commitment():
        raise ValueError("source records, case bytes or independently fixed answers differ from the freeze")
    cases, expected, provenance = build()
    for key, case in cases.items():
        if literal_oracle(case) != expected[key]:
            raise ValueError("exhaustive adjudicator disagrees with independently frozen literal answers")
    controls = sum(negative_replay(x) for x in expected.values())
    specialists = ROOT / "qualification/evolution_binding_control.py"
    arms = {
        "constructed": ["-m", "cryptogenesis.evidence_binding", "--arm", "compressed"],
        "candidate_exact": ["-m", "cryptogenesis.evidence_binding", "--arm", "exact"],
        "relation_ablation": ["-m", "cryptogenesis.evidence_binding", "--arm", "literals"],
        "separate_specialist": ["/control.py"],
    }
    if direct:
        arms["blind_frontier"] = ["/direct.py"]
    rounds = []
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "case.json"
        path.write_bytes(b"{}")
        prefix = command(path)
        launch = ["--chdir", "/code", "/usr/bin/python3", "-sB", "-c", METER]
        candidate = ["--ro-bind", str(root / "cryptogenesis"), "/code/cryptogenesis"]
        mounts = {"constructed": candidate, "candidate_exact": candidate,
                  "relation_ablation": candidate, "separate_specialist": ["--ro-bind", str(specialists), "/control.py"]}
        if direct:
            mounts["blind_frontier"] = ["--ro-bind", str(direct), "/direct.py"]
        isolation, isolation_cost = _isolation([*prefix, *launch])
        for repeat in (0, 1):
            timings = {}
            for index, (name, case) in enumerate(cases.items()):
                raw = canonical(case)
                path.write_bytes(raw)
                pin = sha256(raw).hexdigest()
                methods = list(arms)
                # Balance ordering by case and swap it for the repeat.
                offset = index % len(methods)
                order = methods[offset:] + methods[:offset]
                for arm in (reversed(order) if repeat else order):
                    row = {"case": name, "input_sha256": pin, "matched": False}
                    wall, cpu = perf_counter_ns(), process_time_ns()
                    try:
                        result, cost = _phase([*prefix, *mounts[arm], *launch, *arms[arm], "--input", "/case.json", "--expected-sha256", pin])
                    except (subprocess.SubprocessError, ValueError) as error:
                        row["failure"] = str(error)
                    else:
                        row.update(matched=accept(result, expected[name]), decisions=result.get("decisions") if isinstance(result, dict) else None,
                                   meters=cost)
                    row["reviewer_cpu_ns"] = process_time_ns() - cpu
                    row["elapsed_including_review_ns"] = perf_counter_ns() - wall
                    timings.setdefault(arm, []).append(row)
            rounds.append(timings)
    # Two-side substitutions can preserve every learned equality while changing
    # an independently enrolled committee policy. Check the full public pin pair.
    policy = cases["checkpoint-policy-bindings"]
    roots = {(r["pin_policy"], r["witness_policy"]) for r in policy["positive"]}
    paired = policy["queries"][3]
    pair_present = (paired["pin_policy"], paired["witness_policy"]) in roots
    if pair_present or expected["checkpoint-policy-bindings"][3] != "consistent":
        raise ValueError("scope check did not exercise the enrollment boundary")
    summary = []
    for trial in rounds:
        by_arm = {}
        for arm, rows in trial.items():
            errors = Counter()
            for r in rows:
                truth = expected[r["case"]]
                if not isinstance(r.get("decisions"),list) or len(r["decisions"]) != len(truth):
                    errors["malformed_or_unavailable_queries"] += len(truth)
                    continue
                for true, actual in zip(truth, r["decisions"], strict=True):
                    if true != actual:
                        errors[f"{true}_reported_{actual}"] += 1
            by_arm[arm] = {
                "accepted_cases": sum(r["matched"] for r in rows), "cases": len(rows),
                "decisions": sum(len(expected[r["case"]]) for r in rows),
                "errors": dict(errors),
                "payload_cpu_ns": sum(r["meters"]["payload_cpu_ns"] for r in rows if "meters" in r),
                "launcher_visible_cpu_ns": sum(r["meters"]["launcher_visible_cpu_ns"] for r in rows if "meters" in r),
                "elapsed_including_review_ns": sum(r["elapsed_including_review_ns"] for r in rows),
                "peak_payload_rss_kib": max((r["meters"]["payload_max_rss_kib"] for r in rows if "meters" in r), default=None),
            }
        summary.append(by_arm)
    return {"schema": "cryptogenesis.evolution-binding-independent.v1", "provenance": {**provenance,
                "candidate_sha256": sha256((root / "cryptogenesis/evidence_binding.py").read_bytes()).hexdigest(),
                "reviewer_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
                "exact_specialist_sha256": sha256(specialists.read_bytes()).hexdigest(),
                "direct_solver_sha256": sha256(direct.read_bytes()).hexdigest() if direct else None},
            "freeze": commitment(), "methods": list(arms), "isolation": isolation, "isolation_cost": isolation_cost,
            "rejected_result_substitutions": controls, "summary": summary, "rounds": rounds,
            "scope_control": {"training_consistency": expected["checkpoint-policy-bindings"][3],
                              "published_enrollment_pair_match": pair_present,
                              "enrolled_pairs": len(roots), "live_or_cryptographic_qualification": False},
            "cost_scope": {"metered": ["cold candidate CPU", "peak RSS", "process and passive review elapsed"],
                           "overlap": "Launcher-visible CPU and child CPU may overlap. Report separately.",
                           "partially_observed": ["qualification", "construction", "failed attempts", "retention"],
                           "unmetered": {"author_model_inference": None, "human_intervention": None,
                                        "future_maintenance": None, "complete_lifecycle_cpu": None},
                           "stronger_complete_cost_claim": False}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate-root", type=Path, required=True)
    parser.add_argument("--direct-solver", type=Path)
    args = parser.parse_args()
    report = qualify(args.candidate_root.resolve(), args.direct_solver.resolve() if args.direct_solver else None)
    print(json.dumps(report, sort_keys=True, indent=2))
    return int(any(v["accepted_cases"] != v["cases"] for r in report["summary"] for arm, v in r.items() if arm != "relation_ablation"))


if __name__ == "__main__":
    raise SystemExit(main())
