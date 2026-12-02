"""Run a bounded FRONTIER Ω successor study over public CRYPTOGENESIS history."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time

from .archive import verify_archive
from .codec import MAX_BYTES, canonical, loads
from .crypto import OpenSSLCrypto
from .frontier_adapter import connect
from .frontier_research import (
    HEX, MAX_ARCHIVE, MAX_CALLS, ObservedVerifier, VerificationBudgetExceeded, directory,
    environment, object_digest, observe_sources, read_bounded, retain, retained, sha256, status,
)
from .ledger import block_id
from .research import EVIDENCE_SCHEMA, PROPOSAL_SCHEMA, ResearchJournal

SCHEMA = "cryptogenesis.research.successor-seed.v1"
ADVISORY = "cryptogenesis.research.successor-advisory.v1"
CASES = ("continued_history", "missing_completion", "stale_checkpoint_height", "conflicting_checkpoint")
FOOTER = "cryptogenesis.archive.end.v1"
CLAIM = "Verify supply and retirement continuity beyond a retained certified checkpoint."
CODE = Path(__file__).resolve().parent
COMPARATORS = {
    "baseline": "Full archive replay with fresh in-process memoization in each mission.",
    "persistent": "Direct archive checks with an independently populated, receipt-pinned persistent signature memo.",
}
HEX_COMMITMENT = re.compile(r"[a-f0-9]{96}:[a-f0-9]{96}\Z")


def crypto_dependency_identity(backend):
    """Identify loaded cryptography as well as the version and executable."""
    ldd = shutil.which("ldd")
    maps = Path("/proc/self/maps")
    if ldd is None or not maps.is_file():
        raise ValueError("this study requires Linux with resolvable cryptographic shared libraries")
    result = subprocess.run(
        [ldd, backend.binary], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        timeout=10, check=True, text=True,
    )
    linked = {
        path for path in re.findall(r"=> (/\S+)", result.stdout)
        if Path(path).name.startswith(("libcrypto.", "libssl."))
    }
    loaded = {
        line.split(maxsplit=5)[5] for line in maps.read_text(encoding="ascii", errors="replace").splitlines()
        if len(line.split(maxsplit=5)) == 6 and "libsodium.so" in line.split(maxsplit=5)[5]
    }
    if len(linked) != 2 or len(loaded) != 1:
        raise ValueError("cannot determine the exact OpenSSL and libsodium identity required for reuse")
    return {
        Path(path).name: sha256(read_bounded(Path(path).resolve(strict=True), 32 * 1024 * 1024))
        for path in sorted(linked | loaded)
    }


def collect_inputs(archive_path, checkpoint_path, *, prefix_height=None, allow_full_prefix=False):
    contents = read_bounded(archive_path, MAX_ARCHIVE)
    checkpoint = loads(read_bounded(checkpoint_path, 4096))
    lines = contents.splitlines(keepends=True)
    if (len(lines) < 3 or len(lines) > 10002
            or any(not line.endswith(b"\n") or len(line) > MAX_BYTES + 1 for line in lines)):
        raise ValueError("the successor study needs a bounded complete archive with at least one block")
    footer = loads(lines[-1])
    if (type(footer) is not dict or set(footer) != {"format", "height", "chain_id", "tip"}
            or footer["format"] != FOOTER or type(footer["height"]) is not int
            or footer["height"] != len(lines) - 2):
        raise ValueError("invalid source archive completion record")
    if (type(checkpoint) is not dict or set(checkpoint) != {"schema", "chain_id", "height", "block_id"}
            or type(checkpoint["schema"]) is not int or checkpoint["schema"] != 1
            or type(checkpoint["height"]) is not int or checkpoint["height"] != footer["height"]
            or checkpoint["block_id"] != footer["tip"] or checkpoint["chain_id"] != footer["chain_id"]
            or any(type(value) is not str or HEX_COMMITMENT.fullmatch(value) is None
                   for value in (checkpoint["block_id"], checkpoint["chain_id"]))):
        raise ValueError("supply an external checkpoint pinned to the full archive's exact terminal block")
    height = checkpoint["height"]
    if prefix_height is None:
        prefix_height = height - 1
    latest_prefix = height if allow_full_prefix else height - 1
    if type(prefix_height) is not int or not 1 <= prefix_height <= latest_prefix:
        raise ValueError("the retained height must precede the successor checkpoint")
    body = loads(lines[prefix_height])["body"]
    if body["height"] != prefix_height:
        raise ValueError("the archive does not contain the requested retained height")
    early = {"schema": 1, "chain_id": footer["chain_id"], "height": prefix_height, "block_id": block_id(body)}
    if prefix_height == height and early != checkpoint:
        raise ValueError("the earlier archive does not match its pinned terminal checkpoint")
    early_footer = {"format": FOOTER, "chain_id": early["chain_id"], "height": early["height"], "tip": early["block_id"]}
    prefix = b"".join(lines[:prefix_height + 1]) + canonical(early_footer) + b"\n"
    return contents, checkpoint, prefix, early


def summary(ledger):
    state = ledger.state
    return {
        **status(ledger),
        "supply": sum(account["balance"] for account in state["accounts"].values()),
        "retired_families": state["retired_families"],
        "epoch": state["epoch"],
    }


def claim_matches(current, previous, checkpoint):
    return (current["chain_id"] == previous["chain_id"] == checkpoint["chain_id"]
            and current["height"] == checkpoint["height"] > previous["height"]
            and current["tip"] == checkpoint["block_id"]
            and current["supply"] == previous["supply"]
            and set(previous["retired_families"]) <= set(current["retired_families"])
            and current["epoch"] >= previous["epoch"])


def dependencies(backend, source_receipt):
    return {
        "runtime": object_digest(environment(backend)),
        "linked_libraries": object_digest(crypto_dependency_identity(backend)),
        "research_code": sha256(read_bounded(Path(__file__), 512 * 1024)),
        **({"public_source_observation": source_receipt} if source_receipt else {}),
    }


def measure_prefix(path, checkpoint):
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    verifier = ObservedVerifier(OpenSSLCrypto())
    prefix = summary(verify_archive(path, checkpoint=checkpoint, crypto=verifier))
    elapsed = {"elapsed_ns": time.perf_counter_ns() - wall, "process_cpu_ns": time.process_time_ns() - cpu,
               "openssl_calls": verifier.calls}
    return prefix, elapsed, verifier.verified


def save_seed(state, prefix_file, early, scope):
    prefix, observations, verified = measure_prefix(prefix_file, early)
    if not verified:
        raise ValueError("the retained prefix did not exercise real signature checks")
    record = {
        "schema": SCHEMA, "scope": scope, "prefix": prefix,
        "signature_fingerprints": sorted(verified), "measurements": observations,
    }
    persistence_started = time.perf_counter_ns()
    receipt = retain(state / "seeds", record)
    persistence = {"elapsed_ns": time.perf_counter_ns() - persistence_started,
                   "seed_bytes": (state / "seeds" / (receipt + ".json")).stat().st_size}
    return receipt, record, persistence


def load_seed(state, receipt, scope):
    previous = retained(state / "seeds", receipt)
    if (type(previous) is not dict or set(previous) != {"schema", "scope", "prefix", "signature_fingerprints", "measurements"}
            or previous["schema"] != SCHEMA or previous["scope"] != scope):
        raise ValueError("retained seed no longer applies: source, verifier, checkpoint or prefix changed")
    signatures = previous["signature_fingerprints"]
    if (type(signatures) is not list or not 1 <= len(signatures) <= MAX_CALLS
            or any(type(item) is not str or HEX.fullmatch(item) is None for item in signatures)
            or signatures != sorted(set(signatures))):
        raise ValueError("invalid retained signature fingerprints")
    return previous


def rejects_changed_scope(state, receipt, scope):
    changed = {**scope, "dependencies": {**scope["dependencies"], "research_code": "0" * 64}}
    try:
        load_seed(state, receipt, changed)
    except ValueError:
        return True
    return False


def flywheel_record(state, frontier, receipt, scope, *, record):
    conditions = {**scope["dependencies"], "prefix": scope["bytes"], "anchor": scope["checkpoint"]}
    root = directory(state / "flywheel") / receipt
    if record:
        artifact = {
            "instrument": {"path": "cryptogenesis/sovereign_research.py",
                           "sha256": sha256(read_bounded(Path(__file__), 512 * 1024))},
            "applicability": {
                "schema_version": 1, "conditions": conditions, "uncertainty": "Bounded research with a locally pinned seed",
                "assumptions": ["Trusted local retention and unchanged cryptography dependencies"], "failures": [],
            },
            "generative_operator": {"language": "SovereignArchiveReplay", "program": {"seed_receipt": receipt}},
            "provenance": {"frontier_sha": frontier.provenance()["revision"]},
            "verification": {"status": "verified-in-scope", "receipt_sha256": receipt},
            "costs": {"authority": "Public archive only"}, "exposure": [], "supersedes": [],
        }
        frontier.retention.store(root, artifact)
    findings = frontier.retention.retrieve(root, {"schema_version": 1, "conditions": conditions}, CODE.parent)
    active = [item for item in findings["records"] if item["record"]["verification"]["receipt_sha256"] == receipt]
    if len(active) != 1:
        raise ValueError("FRONTIER Ω did not recover exactly one compatible instrument")
    return active[0]["id"]


def build_cases(work, full, checkpoint, prefix, early, prefix_state, bound_dependencies):
    inputs = {
        "continued_history": (full, checkpoint),
        "missing_completion": (full.rsplit(b"\n", 2)[0] + b"\n", checkpoint),
        "stale_checkpoint_height": (prefix, checkpoint),
        "conflicting_checkpoint": (full, {**checkpoint, "block_id": early["block_id"]}),
    }
    workload = {}
    for name, (data, anchor) in inputs.items():
        path = work / (name + ".jsonl")
        path.write_bytes(data)
        workload[name] = (path, anchor)
    experiments = [
        {"id": case, "priority": 100 - index,
         "spec": {"case": case, "archive": sha256(inputs[case][0]),
                  "checkpoint": object_digest(inputs[case][1]), "prefix_state": object_digest(prefix_state)},
         "dependencies": bound_dependencies}
        for index, case in enumerate(CASES)
    ]
    return workload, experiments


def study(frontier, cases, experiments, previous, *, seed=(), changed_seed_rejected=None):
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    verifier = ObservedVerifier(OpenSSLCrypto(), seed)

    def verify(spec):
        label = spec["case"]
        path, checkpoint = cases[label]
        try:
            resumed = summary(verify_archive(path, checkpoint=checkpoint, crypto=verifier))
        except VerificationBudgetExceeded:
            raise
        except ValueError:
            return {"accepted": label != "continued_history", "archive_accepted": False}
        accepted = label == "continued_history" and claim_matches(resumed, previous, checkpoint)
        return {"accepted": accepted, "archive_accepted": True, "terminal": resumed}

    drift = {}
    if changed_seed_rejected is not None:
        drift["changed_seed_rejected"] = changed_seed_rejected
    if frontier is None:
        outcomes = {entry["id"]: verify(entry["spec"]) for entry in experiments}
        harness_metrics = {}
    else:
        index = frontier.evidence_index("cryptogenesis-signed-archive-and-supply")
        outcome = frontier.successor_select(index, experiments, len(CASES), verify)
        if outcome["unresolved"] or len(outcome["outcomes"]) != len(CASES):
            raise ValueError("the successor did not complete the fixed research workload")
        outcomes = {item["id"]: item["result"] for item in outcome["outcomes"]}
        first = experiments[0]
        changed = {**first["dependencies"], "research_code": "0" * 64}
        drift.update({
            "current_initially_reused": not index.needs_verification(first["spec"], first["dependencies"]),
            "changed_requires_verification": index.needs_verification(first["spec"], changed),
            "cached_checks_invalidated": index.invalidate(["research_code"]),
            "previous_requires_verification": index.needs_verification(first["spec"], first["dependencies"]),
        })
        harness_metrics = {"harness_new_checks": outcome["verification_calls"]}
    if changed_seed_rejected is None:
        drift["no_retained_evidence_used"] = verifier.retained_hits == 0
    return {
        "outcomes": outcomes,
        "workload_checks": len(outcomes),
        **harness_metrics,
        "openssl_calls": verifier.calls,
        "reuse_hits": verifier.retained_hits,
        "elapsed_ns": time.perf_counter_ns() - wall,
        "process_cpu_ns": time.process_time_ns() - cpu,
        "dependency_drift": drift,
    }


def make_graph(frontier, receipt, record, outcomes, provenance):
    objectives = [
        ("seed", "Verify and retain a shorter certified history", ["prefix_verified"], [True]),
        ("successor", CLAIM, list(CASES), [outcomes["candidate"]["outcomes"][case]["accepted"] for case in CASES]),
    ]
    complete = {"nodes": [], "edges": []}
    for label, objective, identifiers, checks in objectives:
        sources = [{"title": name} for name in provenance["sha256"]]
        state = {
            "objective": objective,
            "workshop": {"uncertainty": "Does this evidence establish the exact declared archive scope?",
                         "routes": ["Fresh verification", "Compatible evidence reuse"], "sources": sources,
                         "case_ids": identifiers},
            "artifacts": {"seed-receipt": {"sha256": receipt}, "research-record": {"sha256": record}},
            "verification": {"checks": [{"passed": passed} for passed in checks]},
            "spec": {"inherited_capability": receipt} if label == "successor" else {},
        }
        graph = frontier.graph(state, {"status": "admitted" if all(checks) else "rejected"},
                               [{"run_id": "crypto", "provider": "OpenSSL", "model": "signature-verification"}])
        complete["nodes"].extend({
            **node, "id": f"{label}/{node['id']}",
            "title": node["title"].replace(" · ", " | "),
        } for node in graph["nodes"])
        complete["edges"].extend({**edge, "from": f"{label}/{edge['from']}", "to": f"{label}/{edge['to']}"}
                                 for edge in graph["edges"])
    complete["edges"].append({"from": "successor/parent", "type": "inherits", "to": "seed/artifact:seed-receipt"})
    return complete


def create_comparison(journal, comparator, workload, scope):
    identity = object_digest(scope["dependencies"])
    policy = object_digest({"security": "research admission only", "verifier": identity,
                            "required": list(CASES), "trusted_seed_required": True})
    arms = {"baseline": comparator, "candidate": "candidate"}
    artifacts = {role: {"artifact_sha256": object_digest({"arm": arm, "identity": identity}),
                         "security_policy_sha256": policy} for role, arm in arms.items()}
    proposal = {
        "schema": PROPOSAL_SCHEMA, "title": CLAIM,
        "hypothesis": "The connected research workflow reduces native verification calls by at least 10 percent.",
        "baseline_rationale": COMPARATORS[comparator],
        "workload_sha256": object_digest(workload), **artifacts,
        "acceptance": {"objective": {"metric": "total_openssl_calls", "direction": "lower",
                                     "min_improvement_bps": 1000},
                       "guardrails": [], "required_security_cases": list(CASES) + ["dependency_drift", "matched_decisions"]},
    }
    return journal.create(proposal)["proposal_id"], proposal


def check_results(run):
    drift = run["dependency_drift"]
    harness_complete = ("harness_new_checks" not in run or
                        drift["current_initially_reused"] and drift["changed_requires_verification"]
                        and drift["cached_checks_invalidated"] == len(CASES)
                        and drift["previous_requires_verification"])
    scope_checked = drift.get("changed_seed_rejected", drift.get("no_retained_evidence_used"))
    return {**{case: run["outcomes"][case]["accepted"] for case in CASES},
            "dependency_drift": bool(harness_complete and scope_checked)}


def publish_evaluation(state, journal, comparator, comparison, runs, costs, scope, receipt):
    proposal_id, proposal = comparison
    decisions_match = runs[comparator]["outcomes"] == runs["candidate"]["outcomes"]
    identity = object_digest(scope["dependencies"])
    evidence = {}
    for role, arm in (("baseline", comparator), ("candidate", "candidate")):
        run = runs[arm]
        saved = retain(state / "observations", {"arm": arm, "seed_receipt": receipt,
                                                 "cost": costs[arm], "result": run})
        evidence[role] = {
            **proposal[role], "workload_sha256": proposal["workload_sha256"],
            "environment_sha256": identity, "run_log_sha256": saved, "measurement_kind": "observed",
            "metrics": {"total_openssl_calls": costs[arm]["both_cycles_openssl_calls"]},
            "security_cases": {**check_results(run), "matched_decisions": decisions_match},
        }
    return journal.evaluate(proposal_id, {
        "schema": EVIDENCE_SCHEMA, "proposal_id": proposal_id, **evidence,
        "notes": "Observed replay of a fixed archive workload. Counts include the first verified mission for each arm. The journal decision confers no deployment authority.",
    })


def retain_advisory(state, evaluations, graph, seed, setup, checkpoint, provenance, costs, source_receipt,
                    qualification_passed):
    journal = ResearchJournal(state / "research-journal.jsonl")
    evaluation = evaluations["persistent"]
    result = evaluation["payload"]["decision"]
    if not qualification_passed:
        status = "qualification-failed"
    elif result["status"] == "review-ready":
        status = "ready-for-independent-review"
    else:
        status = "retain-conventional-verifier"
    proposal = {
        "schema": ADVISORY,
        "status": status,
        "production_authorized": False,
        "recommendation": "Evaluate exact prefix verification reuse for advisory archive research only.",
        "baseline": COMPARATORS["persistent"],
        "cold_comparison": {"baseline": COMPARATORS["baseline"], "evaluation": evaluations["baseline"]["record_id"],
                            "decision": evaluations["baseline"]["payload"]["decision"]},
        "assumptions": [
            "The archive terminal checkpoint and prior local receipt digests were retained through an independent trusted channel.",
            "The verifier, loaded cryptographic libraries and upstream component digests are unchanged.",
            "Every previously unseen signature still goes through the ordinary native verification backend.",
        ],
        "proposal": journal.export_proposal(evaluation["proposal_id"]),
        "evaluation": evaluation["record_id"],
        "checks_and_costs": evaluation["payload"]["evidence"],
        "measured_both_cycles": {
            role: {name: run[name] for name in ("both_cycles_openssl_calls", "total_measured_wall_ns")}
            for role, run in costs.items()
        },
        "graph_sha256": graph,
        "source_receipt": source_receipt,
        "checkpoint": checkpoint,
        "frontier": provenance,
        "reproduce": [
            "python", "-m", "cryptogenesis.sovereign_research", "--phase", "compare",
            "--archive", "PUBLIC_ARCHIVE", "--checkpoint", "PINNED_TERMINAL_CHECKPOINT",
            "--state", "EXISTING_RESEARCH_STATE", "--frontier-source", "PINNED_FRONTIER_SOURCE",
            "--receipt", seed, "--setup-receipt", setup,
            *(("--source-receipt", source_receipt) if source_receipt else ()),
        ],
        "independent_review_gate": [
            "Use an independently retained public history and terminal checkpoint.",
            "Reproduce all three arms and the dependency invalidation checks from the same source.",
            "Review failure cases and cost with retention preparation included.",
        ],
    }
    return retain(state / "upgrade-proposals", proposal)


def load_advisory(state, receipt):
    advisory = retained(state / "upgrade-proposals", receipt)
    if type(advisory) is not dict or advisory.get("schema") != ADVISORY or advisory.get("production_authorized") is not False:
        raise ValueError("the receipt does not identify an advisory successor proposal")
    return advisory


def arm_cost(first_cycle, next_cycle, shared_setup_ns, arm_setup_ns=0):
    return {
        "first_cycle": first_cycle, "next_cycle": next_cycle,
        "shared_setup_ns": shared_setup_ns, "arm_setup_ns": arm_setup_ns,
        "both_cycles_openssl_calls": first_cycle["openssl_calls"] + next_cycle["openssl_calls"],
        "total_measured_wall_ns": shared_setup_ns + arm_setup_ns + first_cycle["elapsed_ns"]
                                  + next_cycle["elapsed_ns"],
    }


def execute(archive, checkpoint, state, frontier_source, *, phase="all", receipt=None,
            setup_receipt=None, source_receipt=None, prefix_height=None):
    if phase not in {"all", "retain", "compare"}:
        raise ValueError("invalid research phase")
    setup_started = time.perf_counter_ns()
    state = directory(Path(state))
    control_state = directory(state / "persistent-control")
    observation_identity = None
    if source_receipt is not None:
        observation = retained(state / "source-observations", source_receipt)
        if type(observation) is not dict or observation.get("schema") != "cryptogenesis.research.source-observations.v1":
            raise ValueError("source receipt is not an observation")
        observation_identity = object_digest({
            name: {key: observation["sources"][name].get(key) for key in ("url", "status", "sha256")}
            for name in observation["sources"]
        })
    if phase == "compare":
        if receipt is None or setup_receipt is None:
            raise ValueError("comparison needs the prior trusted seed and setup receipts")
        setup = retained(state / "seed-costs", setup_receipt)
        if type(setup) is not dict or setup.get("seed_receipt") != receipt:
            raise ValueError("setup receipt belongs to a different seed")
        if not {"baseline", "persistent", "candidate"} <= setup.keys():
            raise ValueError("retain a fresh prefix with this research runtime before comparison")
        prefix_height = setup["baseline"]["prefix"]["height"]
    full, anchor, prefix, early = collect_inputs(archive, checkpoint, prefix_height=prefix_height,
                                                   allow_full_prefix=phase == "retain")
    backend = OpenSSLCrypto()
    scope = {"bytes": sha256(prefix), "checkpoint": object_digest(early),
             "dependencies": dependencies(backend, observation_identity)}
    common_setup_ns = time.perf_counter_ns() - setup_started
    frontier_started = time.perf_counter_ns()
    frontier = connect(frontier_source)
    provenance = frontier.provenance()
    candidate_scope = {**scope, "dependencies": {
        **scope["dependencies"], "frontier_sources": object_digest(provenance),
        "frontier_adapter": sha256(read_bounded(CODE / "frontier_adapter.py", 512 * 1024)),
    }}
    frontier_setup_ns = time.perf_counter_ns() - frontier_started
    with tempfile.TemporaryDirectory(prefix="cryptogenesis-sovereign-research-") as path:
        work = Path(path)
        prefix_started = time.perf_counter_ns()
        prefix_file = work / "prefix.jsonl"
        prefix_file.write_bytes(prefix)
        prefix_stage_ns = time.perf_counter_ns() - prefix_started
        if phase in {"retain", "all"}:
            baseline_prefix, cold_first, _ = measure_prefix(prefix_file, early)
            control_receipt, _, control_writes = save_seed(control_state, prefix_file, early, scope)
            receipt, prior, candidate_writes = save_seed(state, prefix_file, early, candidate_scope)
            phase_started = time.perf_counter_ns()
            frontier_identity = flywheel_record(state, frontier, receipt, candidate_scope, record=True)
            candidate_flywheel_ns = time.perf_counter_ns() - phase_started
            setup = {
                "seed_receipt": receipt,
                "first_process_setup_ns": common_setup_ns + prefix_stage_ns if phase == "retain" else 0,
                "baseline": {"prefix": baseline_prefix, "measurements": cold_first},
                "persistent": {"seed_receipt": control_receipt, "persistence": control_writes},
                "candidate": {"flywheel_record": frontier_identity, "persistence": candidate_writes,
                              "extra_setup_ns": candidate_flywheel_ns + candidate_writes["elapsed_ns"]
                                                + (frontier_setup_ns if phase == "retain" else 0)},
            }
            setup_receipt = retain(state / "seed-costs", setup)
            if phase == "retain":
                return {"seed_receipt": receipt, "setup_receipt": setup_receipt, "seed": prior["prefix"],
                        "cost": setup, "upstream": provenance}

        restore_started = time.perf_counter_ns()
        prior = load_seed(state, receipt, candidate_scope)
        inherited = flywheel_record(state, frontier, receipt, candidate_scope, record=False)
        if setup["candidate"]["flywheel_record"] != inherited:
            raise ValueError("retained setup does not bind the current scoped instrument")
        candidate_drift_rejected = rejects_changed_scope(state, receipt, candidate_scope)
        candidate_restore_ns = time.perf_counter_ns() - restore_started
        restore_started = time.perf_counter_ns()
        control_receipt = setup["persistent"]["seed_receipt"]
        control = load_seed(control_state, control_receipt, scope)
        control_drift_rejected = rejects_changed_scope(control_state, control_receipt, scope)
        control_restore_ns = time.perf_counter_ns() - restore_started

        baseline_prefix = setup["baseline"]["prefix"]
        if baseline_prefix != prior["prefix"] or baseline_prefix != control["prefix"]:
            raise ValueError("independent prefix verification disagrees across research arms")
        fixtures_started = time.perf_counter_ns()
        cases, experiments = build_cases(work, full, anchor, prefix, early, baseline_prefix,
                                         candidate_scope["dependencies"])
        journal = ResearchJournal(state / "research-journal.jsonl")
        comparisons = {arm: create_comparison(journal, arm, experiments, candidate_scope) for arm in COMPARATORS}
        shared_setup_ns = (setup["first_process_setup_ns"] + common_setup_ns + prefix_stage_ns
                           + time.perf_counter_ns() - fixtures_started)
        runs = {
            "baseline": study(None, cases, experiments, baseline_prefix),
            "persistent": study(None, cases, experiments, baseline_prefix,
                                seed=control["signature_fingerprints"],
                                changed_seed_rejected=control_drift_rejected),
            "candidate": study(frontier, cases, experiments, prior["prefix"],
                               seed=prior["signature_fingerprints"],
                               changed_seed_rejected=candidate_drift_rejected),
        }
    control_persistence = setup["persistent"]["persistence"]
    candidate_setup = setup["candidate"]
    costs = {
        "baseline": arm_cost(setup["baseline"]["measurements"], runs["baseline"], shared_setup_ns),
        "persistent": {
            **arm_cost(control["measurements"], runs["persistent"], shared_setup_ns,
                       control_persistence["elapsed_ns"] + control_restore_ns),
            "retention_setup": control_persistence, "restore_ns": control_restore_ns,
        },
        "candidate": {
            **arm_cost(prior["measurements"], runs["candidate"], shared_setup_ns,
                       candidate_setup["extra_setup_ns"] + candidate_restore_ns + frontier_setup_ns),
            "retention_setup": candidate_setup["persistence"], "restore_ns": candidate_restore_ns,
        },
    }
    evaluations = {arm: publish_evaluation(state, journal, arm, comparison, runs, costs, candidate_scope, receipt)
                   for arm, comparison in comparisons.items()}
    primary = evaluations["persistent"]
    graph_started = time.perf_counter_ns()
    graph = make_graph(frontier, receipt, primary["record_id"], runs, provenance)
    graph_receipt = retain(state / "graphs", graph)
    graph_ns = time.perf_counter_ns() - graph_started
    costs["candidate"]["graph_ns"] = graph_ns
    costs["candidate"]["total_measured_wall_ns"] += graph_ns
    decisions_match = runs["baseline"]["outcomes"] == runs["persistent"]["outcomes"] == runs["candidate"]["outcomes"]
    qualification_passed = decisions_match and all(all(check_results(run).values()) for run in runs.values())
    advisory = retain_advisory(state, evaluations, graph_receipt, receipt, setup_receipt, anchor,
                               provenance, costs, source_receipt, qualification_passed)
    result = {
        "seed_receipt": receipt, "setup_receipt": setup_receipt, "flywheel_record": inherited,
        "persistent_control_seed_receipt": control_receipt,
        "source_receipt": source_receipt,
        "upstream": provenance, "first_checkpoint": early, "successor_checkpoint": anchor,
        "graph_sha256": graph_receipt, "upgrade_proposal_sha256": advisory, "costs": costs,
        "decisions_match": decisions_match, "qualification_passed": qualification_passed,
        "decision": primary["payload"]["decision"], "evaluation_id": primary["record_id"],
        "comparisons": {arm: {"decision": evaluation["payload"]["decision"], "evaluation_id": evaluation["record_id"]}
                        for arm, evaluation in evaluations.items()},
        "cost_scope": ("Local inputs and fixtures, both native verification missions, arm-specific persistence, "
                       "restoration, and connected source setup and Graph construction. Between-process workloads "
                       "include both setup passes. Common input acquisition and publication of benchmark records are excluded."),
    }
    result["report_sha256"] = retain(state / "reports", result)
    return result


def monitor(state, previous, count, interval):
    observations = []
    for index in range(count):
        result = observe_sources(state, previous)
        previous = result["receipt_sha256"]
        observations.append(result)
        if index + 1 < count:
            time.sleep(interval)
    return observations


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", required=True, type=Path)
    parser.add_argument("--phase", choices=("all", "retain", "compare", "monitor", "proposal"), default="all")
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--checkpoint", type=Path)
    parser.add_argument("--frontier-source", type=Path)
    parser.add_argument("--prefix-height", type=int, help="explicit earlier height for retention, default terminal minus one")
    parser.add_argument("--receipt", help="the locally retained seed SHA-256")
    parser.add_argument("--setup-receipt", help="the locally retained setup-cost SHA-256")
    parser.add_argument("--source-receipt", help="optional local public-source observation SHA-256")
    parser.add_argument("--poll-count", type=int, default=1)
    parser.add_argument("--poll-interval", type=int, default=60)
    args = parser.parse_args(argv)
    if args.phase == "proposal":
        if not args.receipt or any((args.archive, args.checkpoint, args.frontier_source, args.setup_receipt,
                                   args.source_receipt, args.prefix_height is not None)):
            parser.error("proposal export takes exactly --state and the advisory --receipt")
        output = load_advisory(args.state, args.receipt)
    elif args.phase == "monitor":
        if any((args.archive, args.checkpoint, args.frontier_source, args.receipt, args.setup_receipt,
                args.prefix_height is not None)):
            parser.error("source observation takes no archive or executable input")
        if not 1 <= args.poll_count <= 20 or not 30 <= args.poll_interval <= 3600:
            parser.error("monitor accepts 1 to 20 passes separated by 30 to 3600 seconds")
        output = {"observations": monitor(args.state, args.source_receipt, args.poll_count, args.poll_interval)}
    else:
        if not all((args.archive, args.checkpoint, args.frontier_source)):
            parser.error("archive assurance requires --archive, --checkpoint and --frontier-source")
        if args.phase == "compare" and not (args.receipt and args.setup_receipt):
            parser.error("comparison needs both independently retained receipt digests")
        if args.phase == "compare" and args.prefix_height is not None:
            parser.error("comparison uses the retained receipt's prefix height")
        if args.phase != "compare" and (args.receipt or args.setup_receipt):
            parser.error("receipt inputs are only accepted by the comparison phase")
        output = execute(args.archive, args.checkpoint, args.state, args.frontier_source,
                         phase=args.phase, receipt=args.receipt, setup_receipt=args.setup_receipt,
                         source_receipt=args.source_receipt, prefix_height=args.prefix_height)
    print(json.dumps(output, indent=2, sort_keys=True))
    return int(output.get("qualification_passed", True) is not True)


if __name__ == "__main__":
    raise SystemExit(main())
