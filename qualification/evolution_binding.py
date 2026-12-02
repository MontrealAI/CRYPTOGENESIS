"""Construct quarantined receipt checks from pinned, independently generated public evidence."""

from argparse import ArgumentParser
from itertools import combinations
import json
from pathlib import Path
from time import perf_counter_ns, process_time_ns

from cryptogenesis import evidence_binding as binding
from cryptogenesis.codec import canonical
from cryptogenesis.frontier_adapter import connect
from cryptogenesis.research_storage import read_bounded, retain, retained, sha256


ROOT = Path(__file__).resolve().parents[1]
INSTRUMENT = "cryptogenesis/evidence_binding.py"
PINS = {
    "emergence-reserve-public-verifier": "a4d95f68bd6d8ad79fccfd9f8f62e1ff934420ffa1e141ecdc4f05c9eee4cea8",
    "emergence-native-checkpoint": "e8449fd650b3738c354769bde64151d71f5f68e811b177c2d5ff125da0afd54e",
    "sovereign-sqisign-round3": "e4f592ecc6decd202365aebe3b72e601eac45abd1b9f171cdc98bf560bbdc8b1",
    "sovereign-pq-round3": "16d3f226563a9eeb6c9f1eddaae50c733615ea96ff9e8fd59301aae6ba335944",
}


def inventory():
    records = {}
    for name, pin in PINS.items():
        data = read_bounded(ROOT / "evidence" / (name + ".json"), 2 * 1024**2)
        if sha256(data) != pin:
            raise ValueError("public input differs from the reviewed release evidence")
        records[name] = json.loads(data)
    public = records["emergence-reserve-public-verifier"]
    histories = {row["validators"]: row for row in public["replay_cases"]}
    history = []
    for campaign in records["emergence-native-checkpoint"]["campaigns"]:
        report = campaign["report"]
        head = report["head"]
        archive = histories[head["validator_count"]]
        history.append((
            {"digest": report["archive_sha256"], "block": head["anchor"]["block_id"],
             "height": head["anchor"]["height"], "chain": head["anchor"]["chain_id"],
             "alice": head["balances"]["alice"], "bob": head["balances"]["bob"]},
            {"file": archive["ledger_sha256"], "tip": archive["tip"], "index": archive["height"],
             "genesis": archive["chain_id"], "alice_units": archive["balances"]["alice"],
             "bob_units": archive["balances"]["bob"]},
        ))
    faest = next(row for row in records["sovereign-pq-round3"]["results"] if row["id"] == "faest")
    sqisign = records["sovereign-sqisign-round3"]["source"]
    reserve = []
    for family, source_pin in (("faest", faest["archive_sha256"]), ("sqisign", sqisign["sha256"])):
        reserve.append(({"submission": source_pin}, {"verifier_source": public["providers"][family]["archive_sha256"]}))
    return {"historical-ownership-corroboration": history, "reserve-build-provenance": reserve}


def make_task(mission, pairs):
    """Reassort a public record's independent sides and challenge individual field substitutions."""
    if len(pairs) != 2:
        raise ValueError("this frozen source projection covers two reviewed records per workload")
    positive = [{**left, **right} for left, right in pairs]
    negative = []
    for pos, (_, peer) in enumerate(pairs):
        other = pairs[1 - pos][1]
        varying = [key for key in peer if not binding.equal(peer[key], other[key])]
        for key in varying:
            negative.append({**positive[pos], key: other[key]})
        for left, right in combinations(varying, 2):
            negative.append({**positive[pos], left: other[left], right: other[right]})
        for key in peer:
            negative.append({k: v for k, v in positive[pos].items() if k != key})
    return {"schema": binding.SCHEMA, "mission": mission, "positive": positive,
            "negative": negative, "queries": [*positive, *negative]}


def score(task, method):
    start_wall, start_cpu = perf_counter_ns(), process_time_ns()
    program = binding.compile_task(task, method)
    outputs = [binding.decide(program, row) for row in task["queries"]]
    split = len(task["positive"])
    return {"expected_coherent_retained": outputs[:split].count("consistent"),
            "training_disagreements_resolved": outputs[split:].count("inconsistent"),
            "wrong_labels": outputs[:split].count("inconsistent") + outputs[split:].count("consistent"),
            "abstentions": outputs.count("undetermined"),
            "atoms": len(program["atoms"]), "clauses": len(program["reject_training_negatives"]),
            "program_sha256": sha256(canonical(program)), "program_bytes": len(canonical(program)),
            "cpu_ns": process_time_ns() - start_cpu, "elapsed_ns": perf_counter_ns() - start_wall,
            "accepted": outputs == ["consistent"] * split + ["inconsistent"] * (len(outputs) - split)}


def discover(frontier, state):
    tasks = {name: make_task(name, pairs) for name, pairs in inventory().items()}
    scope = {"input": sha256(canonical(PINS)), "constructor": sha256(read_bounded(ROOT / INSTRUMENT, 65536))}
    index = frontier.evidence_index("public-qualification-bindings")
    experiments = [{"id": name + "/" + arm, "priority": 1,
                    "spec": {"mission": name, "method": arm}, "dependencies": scope}
                   for name in sorted(tasks) for arm in binding.ARMS]
    trials = frontier.successor_select(index, experiments, len(experiments),
                                      lambda spec: score(tasks[spec["mission"]], spec["method"]))
    if trials["unresolved"] or trials["verification_calls"] != len(experiments):
        raise ValueError("incomplete frozen development experiment")
    rows = {i["id"]: i["result"] for i in trials["outcomes"]}
    def opportunity(name):
        return rows[name + "/exact"]["training_disagreements_resolved"] - rows[name + "/presence"]["training_disagreements_resolved"]
    mission = min(tasks, key=lambda name: (-opportunity(name), name))
    if opportunity(mission) <= 0:
        return {"status": "no-missing-check-found", "trials": rows, "approval_authority": False}
    passing = [arm for arm in binding.ARMS if rows[mission + "/" + arm]["accepted"]]
    chosen = min(passing, key=lambda arm: (rows[mission + "/" + arm]["program_bytes"], arm))
    program = binding.compile_task(tasks[mission], chosen)
    identity = retain(state / "programs", program)
    if identity != rows[mission + "/" + chosen]["program_sha256"]:
        raise ValueError("program reproduction disagrees with the selected trial")
    graph = frontier.graph({
        "objective": "Independently corroborate public qualification reports",
        "workshop": {"uncertainty": "Can reports with matching shape disagree about the evidence?",
                     "routes": list(binding.ARMS), "sources": [{"title": name} for name in sorted(PINS)],
                     "case_ids": sorted(rows)},
        "artifacts": {"receipt-program": {"sha256": identity}},
        "verification": {"checks": [{"passed": rows[name]["accepted"]} for name in sorted(rows)]},
        "spec": {},
    }, {"status": "awaiting-independent-review"}, [])
    for node in graph["nodes"]:
        node["title"] = node["title"].replace(" · ", " | ")
    results = {"schema": "cryptogenesis.evolution-binding-discovery.v1", "source_commitments": PINS,
               "selection": mission, "method": chosen, "program_sha256": identity, "scope": scope,
               "training_counts": {name: {kind: len(t[kind]) for kind in ("positive", "negative")}
                                   for name, t in tasks.items()},
               "frontier": frontier.provenance(), "graph": retain(state / "graphs", graph),
               "verification_calls": trials["verification_calls"], "trials": rows,
               "human_model_authoring_cost": None, "approval_authority": False}
    return {**results, "discovery_sha256": retain(state / "discoveries", results)}


def record_review(frontier, state, discovery_pin, receipt_file, receipt_pin):
    """Import a separately supplied pin over a positive public review, never sign or deploy."""
    discovery = retained(state / "discoveries", discovery_pin)
    program = retained(state / "programs", discovery["program_sha256"])
    if program != binding.compile_task(make_task(discovery["selection"], inventory()[discovery["selection"]]), discovery["method"]):
        raise ValueError("staged program differs from independent source reconstruction")
    data = read_bounded(receipt_file, 65536)
    if sha256(data) != receipt_pin:
        raise ValueError("external acceptance receipt differs from the supplied pin")
    receipt = json.loads(data, object_pairs_hook=binding.unique)
    expected = {"schema": "cryptogenesis.binding-review.v1", "program_sha256": discovery["program_sha256"],
                "instrument_sha256": sha256(read_bounded(ROOT / INSTRUMENT, 65536)),
                "mission": discovery["selection"], "verified": True}
    if (type(receipt) is not dict or not all(k in receipt and binding.equal(receipt[k], v) for k, v in expected.items())):
        raise ValueError("external acceptance does not bind the qualified instrument and program")
    conditions = {"constructor": expected["instrument_sha256"], "grammar": binding.SCHEMA}
    capability = frontier.retention.store(state / "flywheel", {
        "instrument": {"path": INSTRUMENT, "sha256": expected["instrument_sha256"]},
        "applicability": {"schema_version": 1, "conditions": conditions,
                         "assumptions": ["Independently pinned and labeled public examples; positive conjunctive grammar."],
                         "uncertainty": "Coherence cannot establish authentic source or mathematical validity.", "failures": []},
        "generative_operator": {"language": "binding-evidence", "program": {"method": discovery["method"]}},
        "provenance": {"discovery": discovery_pin, "program": expected["program_sha256"]},
        "verification": {"status": "verified-in-scope", "receipt_sha256": receipt_pin},
        "costs": {"human_and_model": "unmetered"}, "exposure": [], "supersedes": [],
    })
    return {"capability": capability, "external_receipt_sha256": receipt_pin, "approval_authority": False}


def transfer(frontier, state, capability, path, task_pin, receipt_pin):
    conditions = {"constructor": sha256(read_bounded(ROOT / INSTRUMENT, 65536)), "grammar": binding.SCHEMA}
    recovered = frontier.retention.retrieve(state / "flywheel", {"schema_version": 1, "conditions": conditions}, ROOT)
    item = next((r["record"] for r in recovered["records"] if r["id"] == capability), None)
    if item is None or item["verification"]["receipt_sha256"] != receipt_pin:
        raise ValueError("could not recover the externally pinned capability")
    task = binding.load_task(path, task_pin)
    return binding.evaluate(task, item["generative_operator"]["program"]["method"])


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--frontier-source", type=Path, required=True)
    parser.add_argument("--state", type=Path, required=True)
    mode = parser.add_subparsers(dest="mode", required=True)
    mode.add_parser("discover")
    review = mode.add_parser("retain")
    review.add_argument("--discovery", required=True)
    review.add_argument("--review-file", type=Path, required=True)
    review.add_argument("--review-sha256", required=True)
    use = mode.add_parser("transfer")
    use.add_argument("--capability", required=True)
    use.add_argument("--review-sha256", required=True)
    use.add_argument("--input", type=Path, required=True)
    use.add_argument("--expected-sha256", required=True)
    args = parser.parse_args(argv)
    try:
        frontier = connect(args.frontier_source)
        if args.mode == "discover":
            output = discover(frontier, args.state)
        elif args.mode == "retain":
            output = record_review(frontier, args.state, args.discovery, args.review_file, args.review_sha256)
        else:
            output = transfer(frontier, args.state, args.capability, args.input, args.expected_sha256, args.review_sha256)
    except (ValueError, KeyError, OSError) as error:
        parser.exit(1, f"binding research: {error}\n")
    print(json.dumps(output, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
