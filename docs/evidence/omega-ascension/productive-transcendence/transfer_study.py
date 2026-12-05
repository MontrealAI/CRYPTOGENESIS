"""Run the frozen R19 mission interpreter and a direct STELLAR verifier on the same data."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path
import random
import statistics
import subprocess
import tempfile
import time

from conventional_stellar import direct
from cryptogenesis import codec
from qualification import mission_spec

HERE = Path(__file__).resolve().parent
SELECTION_PIN = "0d77ebf26baf95b2118c8cfe978af46ed1d773935b926d5dcd1027cf7ca01821"
METHOD_PIN = "51eb386c8483ccde16ecc3a37c6fd5ebd1c0e62fb231f6292b1570fcee26269a"
PUBLISHED_MISSION = "fe7e73f72c847c09e4050e90117608fe46294498de3787df6831372e36a83d4b"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def load_pinned(path, maximum, digest):
    data = mission_spec.read_bounded(path, maximum)
    if sha(data) != digest:
        raise ValueError(f"pin mismatch: {path.name}")
    return data


def check_mission(mission, documents):
    return {
        name: all(mission_spec.check_acceptance(check, documents) for check in outcome["all"])
        for name, outcome in mission["outcomes"].items()
    }


def checked(result, expected, context):
    if result != expected:
        raise ValueError(f"incorrect decision: {context}")
    return result


def timed(call):
    cpu, wall = time.process_time_ns(), time.perf_counter_ns()
    value = call()
    return value, [time.process_time_ns() - cpu, time.perf_counter_ns() - wall]


def run(samples, directory):
    selection = json.loads(load_pinned(HERE / "stellar-selection.json", 64 * 1024, SELECTION_PIN))
    load_pinned(Path(mission_spec.__file__), 64 * 1024, METHOD_PIN)
    if selection["frozen_interpreter_sha256"] != METHOD_PIN:
        raise ValueError("transfer selected for a different interpreter")
    published = mission_spec.parse((HERE / "stellar-review.mission.json").read_bytes())
    if mission_spec.manifest(published)["mission_sha256"] != PUBLISHED_MISSION:
        raise ValueError("changed published-candidate mission")
    artifacts = selection["artifacts"]
    evidence_revision = selection["public_evidence_revision"]
    files = {}
    for artifact, reference in artifacts.items():
        original = subprocess.check_output(["git", "show", f"{evidence_revision}:{reference['path']}"])
        path = directory / f"{artifact}.json"
        path.write_bytes(original)
        files[artifact] = path

    def load_documents():
        return {
            name: codec.loads(load_pinned(path, artifacts[name]["bytes"], artifacts[name]["sha256"]))
            for name, path in files.items()
        }

    def direct_case(documents, case):
        return direct(documents["head"], documents["reader"], documents["measurements"],
                      artifacts["head"]["sha256"], case)

    warm_documents = load_documents()
    rng = random.Random(19)
    trials = []
    scenarios = {}
    workloads = {}
    for case, design in selection["cases"].items():
        prepared = copy.deepcopy(published)
        replacement = design["replacement"]
        if replacement is not None:
            outcome = prepared["outcomes"][replacement["outcome"]]
            check = outcome["all"][replacement["check_index_zero_based"]]
            check["right"] = {"value": replacement["right_value"]}
        specification = codec.canonical(prepared)
        parsed, compile_ns = timed(lambda: mission_spec.parse(specification))
        pin = mission_spec.manifest(parsed)["mission_sha256"]
        final_receipt = mission_spec.assess(parsed, pin, files, {})
        expected = design["expected_outcomes"]
        predictions = {name: value["pass"] for name, value in final_receipt["outcomes"].items()}
        checked(predictions, expected, case)
        checked(final_receipt["predicate_result"], design["expected_predicate"], case)
        checked(direct_case(warm_documents, case), expected, case)
        scenarios[case] = {"mission_sha256": pin, "specification_bytes": len(specification),
                           "authoring_validation_cpu_wall_ns": compile_ns, "receipt": final_receipt}
        workloads[case] = (specification, parsed, pin, expected)

    for _ in range(samples):
        order = list(workloads)
        rng.shuffle(order)
        for case in order:
            encoded, parsed, pin, expected = workloads[case]

            def mission_cold():
                result = mission_spec.assess(mission_spec.parse(encoded), pin, files, {})
                return {name: value["pass"] for name, value in result["outcomes"].items()}

            arms = [
                ("mission-cold", mission_cold),
                ("direct-cold", lambda: direct_case(load_documents(), case)),
                ("mission-warm", lambda: check_mission(parsed, warm_documents)),
                ("direct-warm", lambda: direct_case(warm_documents, case)),
            ]
            rng.shuffle(arms)
            for arm, action in arms:
                result, sample = timed(action)
                checked(result, expected, f"{case}/{arm}")
                trials.append({"case": case, "arm": arm, "cpu_wall_ns": sample})

    median = {}
    for arm in ("mission-cold", "direct-cold", "mission-warm", "direct-warm"):
        times = [row["cpu_wall_ns"] for row in trials if row["arm"] == arm]
        median[arm] = {measure: int(statistics.median(values))
                       for measure, values in zip(("cpu_ns", "wall_ns"), zip(*times))}
    return {
        "schema": "sovereign.productive-mission-transfer/v1",
        "selection_sha256": SELECTION_PIN,
        "interpreter_sha256": METHOD_PIN,
        "source_revision": evidence_revision,
        "authentic_input_bytes_each_cold_trial": sum(item["bytes"] for item in artifacts.values()),
        "distinct_scenario_group_decisions_matched": sum(
            len(case["receipt"]["outcomes"]) for case in scenarios.values()
        ),
        "false_acceptances": 0,
        "scenarios": scenarios,
        "median": median,
        "samples": trials,
        "scope": "Local repeat trials compare pinned-file validation and warm predicate evaluation. Cold means "
                 "reopen and authenticate the inputs with an unspecified OS cache. Construction labor, independent "
                 "adjudication, external storage and network cost are not measured. These are verification controls "
                 "under common administration, not independent native settlement.",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=int, default=20)
    options = parser.parse_args()
    if not 1 <= options.samples <= 200:
        parser.error("--samples must be between 1 and 200")
    with tempfile.TemporaryDirectory(prefix="r19-transfer-") as location:
        print(json.dumps(run(options.samples, Path(location)), separators=(",", ":"), sort_keys=True))
