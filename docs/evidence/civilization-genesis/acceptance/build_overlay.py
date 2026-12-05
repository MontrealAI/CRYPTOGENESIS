#!/usr/bin/env python3
"""Produce the read-only R20 master acceptance overlay from the retained inputs."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent
MASTER_PATH = "docs/evidence/omega-ascension/acceptance.json"
DECISIONS = ("PASS", "FAIL", "BLOCKED", "NOT RUN", "ABSTAIN")
BASE_COUNTS = dict(zip(DECISIONS, (10, 0, 19, 9, 3), strict=True))
EXPECTED_INPUTS = {
    "base-register.json": ("git_blob", "14b5b4bc9c2befd2b163a374382ce5b778300579"),
    "prior-r19-component-register.json": ("git_blob", "b860dd430d596236cdfa4a6a97292622cd30e8fb"),
    "matched-comparison.json": ("git_blob", "8d144f7eedfa3b56a57c95d64d2e447c39f9d3a4"),
    "original-h46-pin.json": ("sha256", "cd9d43aa9e33edf2ca4a3a5131a8a2c971a61968db9ad62ed6eb592180da80ae"),
    "r19-two-revision-sensitivity.json": (
        "sha256", "ddd6cd757de3f50b5fb2c580f36cba878e45c1d2eaf630fec5ef5da213fa07ca"
    ),
    "r19-three-batch-sensitivity.json": (
        "sha256", "7243f7226187052e6f34cb1b345380deb892387d4ea603f2b272eade38dbf32a"
    ),
}


def load(name):
    contents = (ROOT / name).read_bytes()
    expected = EXPECTED_INPUTS.get(name)
    if expected:
        algorithm, digest = expected
        if algorithm == "git_blob":
            prefix = f"blob {len(contents)}\0".encode()
            actual = hashlib.sha1(prefix + contents).hexdigest()
        else:
            actual = hashlib.sha256(contents).hexdigest()
        if actual != digest:
            raise ValueError(f"{name} fails its {algorithm} pin")
    return json.loads(contents)


def workflow_counts(hosted, exact_head):
    pull = hosted["pull_request"]
    workflows = hosted["exact_pull_request_workflows"]
    if pull["head"] != exact_head or any(
        run["head"] != exact_head or run["event"] != "pull_request" for run in workflows
    ):
        raise ValueError("hosted snapshot mixes commit or trigger scopes")
    if hosted["separate_candidate_pending"]["head"] == exact_head:
        raise ValueError("the separate candidate is recorded as the master source")
    return dict(sorted(Counter(run["conclusion"] or run["status"] for run in workflows).items()))


def build():
    base = load("base-register.json")
    index = load("evidence-index.json")
    updates = load("gate-updates.json")
    catalog = index["evidence"]
    ids = {gate["id"] for gate in base["gates"]}
    if len(ids) != len(base["gates"]) or not updates.keys() <= ids:
        raise ValueError("duplicate canonical gate or unrecognized overlay gate")
    for decision, dependencies in base["decisions"].items():
        if not set(dependencies) <= ids:
            raise ValueError(f"{decision} depends on an unknown gate")
    for item in catalog.values():
        for name in item["raw_files"]:
            load(name)

    output = []
    for gate in base["gates"]:
        classification, evidence, observation, next_action = updates.get(gate["id"], (
            "baseline_only",
            [],
            "No newer source-bound evidence for this exact gate was found in the reviewed inputs.",
            gate["next_action"],
        ))
        if classification not in ("direct", "context", "baseline_only"):
            raise ValueError(f"unrecognized evidence classification for {gate['id']}")
        if not set(evidence) <= catalog.keys():
            raise ValueError(f"unrecognized evidence for {gate['id']}")
        output.append({
            **gate,
            "current_decision": gate["status"],
            "prior_decision": gate["status"],
            "refresh": {
                "classification": classification,
                "evidence_refs": evidence,
                "observed_scope": observation,
                "independent_acceptance_added": None,
                "exact_next_executable_action": next_action,
            },
        })

    counts = dict.fromkeys(DECISIONS, 0)
    counts.update(Counter(row["current_decision"] for row in output))
    if counts != BASE_COUNTS or len(output) != 41:
        raise ValueError("master decisions do not match the expected exact 41-gate baseline")
    scope_counts = dict(sorted(Counter(row["refresh"]["classification"] for row in output).items()))
    pr67 = index["revisions"]["pr67"]
    same_blob = set(meta["master_register_blob"] for meta in index["revisions"].values())
    if same_blob != {EXPECTED_INPUTS["base-register.json"][1]}:
        raise ValueError("exact master register changed on a reviewed revision")
    hosted = load("hosted-readback.json")
    return {
        "schema": "sovereign.omega-ascension.master-acceptance-overlay.v1",
        "register_path": MASTER_PATH,
        "canonical_qualification_source": base["qualification_source"],
        "policy": {
            "read_only": True,
            "accepted_component_evidence_is_scoped": True,
            "amends_canonical_register": False,
            "authorizes_operations": False,
            "approves_release": False,
            "refresh_classifications": {
                "direct": "New evidence directly informs an acceptance criterion or a pending condition.",
                "context": "New evidence describes a related scope without exercising the exact gate.",
                "baseline_only": "The exact earlier evidence, adverse controls and next action are carried forward.",
            },
        },
        "source_bindings": index["revisions"],
        "input_sha256": {
            name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
            for name in sorted({*EXPECTED_INPUTS, "evidence-index.json", "gate-updates.json", "hosted-readback.json"})
        },
        "summary": {
            "gates": len(output),
            "preserved_decisions": len(output),
            "changed_decisions": 0,
            "counts": counts,
            "new_evidence_classification_counts": scope_counts,
            "exact_pr67_pull_request_workflows": workflow_counts(hosted, pr67["commit"]),
            "decision_dependencies": base["decisions"],
            "dependent_outcomes": {
                decision: {
                    "qualified": all(
                        row["current_decision"] == "PASS" for row in output if row["id"] in dependencies
                    ),
                    "unmet_required_ids": [
                        row["id"] for row in output
                        if row["id"] in dependencies and row["current_decision"] != "PASS"
                    ],
                }
                for decision, dependencies in base["decisions"].items()
            },
        },
        "evidence": catalog,
        "gates": output,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", type=Path, help="check exact byte reproduction of an existing overlay")
    args = parser.parse_args()
    overlay = json.dumps(build(), ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if args.check:
        if args.check.read_bytes() != overlay.encode():
            parser.exit(1, "Overlay differs from the pinned inputs.\n")
        print("Exact byte reproduction passed.")
    else:
        print(overlay, end="")


if __name__ == "__main__":
    main()
